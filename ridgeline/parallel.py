"""All factions decide at once: the agents' hour (Session.pre_tick for every faction) on several CPU cores.

    from ridgeline.parallel import Agents
    ag = Agents(game, sessions, workers=16)
    ...  ag.pre_tick()          # instead of: for s in sessions: s.pre_tick()

Every faction decides on the state at the start of the hour. The process forks; each child runs the standing orders and
policies of some factions on its copy and writes down what they did (command lines, standing-order calls, direct unit
changes) and how the factions' sessions and policy memories ended up. The parent then applies the factions' actions one
faction after another and takes over their sessions. So a faction does not see, within the same hour, what another
faction ordered (an offer, a move); it sees it the next time it looks. Hours in which no policy runs (the standing orders
of odd hours) are cheap and run as before, one faction after another.

Children must not touch the GPU (a CUDA context does not survive fork): the GPU engine brings every view up to date
before forking and serves the children from the views.
"""
import os
import pickle
import tempfile
import time
import types

from .engine import Unit

_SKIP = {"g", "p", "policies", "model", "sources", "candidates"}


def _globals_snapshot(fn):
    out = {}
    for k, v in fn.__globals__.items():
        if k.startswith("__") or isinstance(v, (types.FunctionType, types.ModuleType, type, types.BuiltinFunctionType)): continue
        out[k] = v
    return out


class Agents:
    def __init__(self, g, sessions, workers=8, every=(0, 3)):
        self.g = g; self.sess = list(sessions); self.workers = max(1, int(workers)); self.every = set(every)
        self.dir = tempfile.mkdtemp(prefix="rl_agents_", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
        self.stats = dict(parallel_hours=0, fallback=0, secs=0.0); self.cost = {}

    def pre_tick(self):
        g = self.g
        if g.over: return
        live = [s for s in self.sess if s.p.alive]
        if self.workers <= 1 or g.tick % 6 not in self.every or len(live) < 2:
            for s in self.sess: s.pre_tick()
            return
        t0 = time.time()
        if hasattr(g, "sync"): g.sync()
        self.stats["sync"] = self.stats.get("sync", 0.0) + time.time() - t0
        # longest first onto the least loaded worker, by what each faction took last time
        W = min(self.workers, len(live)); groups = [[] for _ in range(W)]; load = [0.0] * W; cost = self.cost
        for s in sorted(live, key=lambda s: -cost.get(s.pid, 1.0)):
            j = min(range(W), key=lambda j: load[j]); groups[j].append(s); load[j] += cost.get(s.pid, 1.0)
        kids = []
        for k, grp in enumerate(groups):
            f = os.path.join(self.dir, "w%d" % k)
            pid = os.fork()
            if pid == 0:
                code = 0
                try: _child(g, grp, f)
                except BaseException: code = 1
                os._exit(code)
            kids.append((pid, f, grp))
        t1 = time.time(); res = {}; kp = {}
        for pid, f, grp in kids:
            _, st = os.waitpid(pid, 0)
            try:
                with open(f, "rb") as fh: r = pickle.load(fh)
                os.remove(f)
            except Exception: continue
            pf, po, k_ = r.pop("_routes", ({}, {}, {}))
            g._pfree.update(pf); g._pown.update(po); kp.update(k_)
            res.update(r)
        t2 = time.time(); self.stats["fork"] = self.stats.get("fork", 0.0) + t1 - t0; self.stats["wait"] = self.stats.get("wait", 0.0) + t2 - t1
        _p0 = g._path                                          # routes through explored land the children already searched
        def _path(src, dst, unit, own, known=None, _p0=_p0):
            if known is not None:
                r = kp.get((src, dst, unit.type if unit else None, unit.owner if unit else -1, own), 0)
                if r != 0: return None if r is None else list(r)
            return _p0(src, dst, unit, own, known)
        g._path = _path
        for s in self.sess:                                   # the factions' actions, one faction after another
            r = res.get(s.pid)
            if r is None:
                if s.p.alive: self.stats["fallback"] += 1; s.pre_tick()
                continue
            self.cost[s.pid] = r.get("took", 1.0); _apply(g, s, r)
        del g._path
        self.stats["parallel_hours"] += 1; self.stats["secs"] += time.time() - t0; self.stats["apply"] = self.stats.get("apply", 0.0) + time.time() - t2


# ---------------------------------------------------------------- the child
def _child(g, grp, path):
    g._child = True
    log = []; depth = [0]
    from .iface import Session
    act0 = Session.act

    def act(self, text):
        if depth[0] == 0: log.append((self.pid, "act", text))
        depth[0] += 1
        try: return act0(self, text)
        finally: depth[0] -= 1
    Session.act = act
    cur = [None]
    for name in ("order_move", "order_hold", "order_prepare", "order_fortify", "_retreat", "event"):
        f0 = getattr(type(g), name)

        def wrap(self, *a, _f0=f0, _n=name, **k):
            if depth[0] == 0:
                aa = [("EXPLORED",) if (x is self.players[cur[0]].explored if cur[0] is not None else False) else (("U", x.id) if isinstance(x, Unit) else x) for x in a]
                kk = {kx: (("EXPLORED",) if (cur[0] is not None and vx is self.players[cur[0]].explored) else vx) for kx, vx in k.items()}
                log.append((cur[0], "g", _n, aa, kk))
            depth[0] += 1
            try: return _f0(self, *a, **k)
            finally: depth[0] -= 1
        setattr(g, name, types.MethodType(wrap, g))
    # direct writes to units outside any order (e.g. the front order setting units to dig)
    track = ("dig", "path", "plan_t", "plan_b", "rout", "settled", "group")
    if hasattr(g, "_dcol"):
        from . import gpu as _gpu
        cls = _gpu.VUnit; vs0 = cls.__setattr__
    else:
        cls = Unit; vs0 = object.__setattr__

    def vset(self, k, v):
        vs0(self, k, v)
        if depth[0] == 0 and cur[0] is not None and k in track:
            log.append((cur[0], "set", self.id, k, list(v) if isinstance(v, list) else v))
    cls.__setattr__ = vset
    # routes worked out here go back to the parent, so that replaying the orders does not search them again
    pf0 = set(g._pfree); po0 = set(g._pown); kp = {}
    _p0 = g._path

    def _path(src, dst, unit, own, known=None, _p0=_p0):
        r = _p0(src, dst, unit, own, known)
        if known is not None and cur[0] is not None and known is g.players[cur[0]].explored:
            kp[(src, dst, unit.type if unit else None, unit.owner if unit else -1, own)] = r
        return r
    g._path = _path
    out = {}
    for s in grp:
        cur[0] = s.pid; n0 = len(log); t_ = time.time()
        s.pre_tick()
        took = time.time() - t_
        st = {k: v for k, v in s.__dict__.items() if k not in _SKIP}
        pol = {name: dict(mem=sc["mem"], ms=sc["ms"], calls=sc["calls"], err=sc["err"], glob=_globals_snapshot(sc["fn"])) for name, sc in s.policies.items()}
        r = dict(took=took, log=[x[1:] for x in log[n0:] if x[0] == s.pid], state=st, pol=pol, src=dict(s.sources), cand=dict(s.candidates))
        try: pickle.dumps(r)
        except Exception:
            r = None                                            # something the policy keeps cannot be copied: the parent runs this faction itself
        if r is not None: out[s.pid] = r
    out["_routes"] = ({k: v for k, v in g._pfree.items() if k not in pf0}, {k: v for k, v in g._pown.items() if k not in po0}, kp)
    with open(path + ".tmp", "wb") as fh: pickle.dump(out, fh, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(path + ".tmp", path)


# ---------------------------------------------------------------- the parent
def _apply(g, s, r):
    units = g.units; ex = s.p.explored
    for e in r["log"]:
        kind = e[0]
        if kind == "act": s.act(e[1])
        elif kind == "g":
            name, a, k = e[1], e[2], e[3]
            a = [ex if x == ("EXPLORED",) else (units.get(x[1]) if isinstance(x, tuple) and len(x) == 2 and x[0] == "U" else x) for x in a]
            if any(x is None for x in a): continue
            k = {kx: (ex if vx == ("EXPLORED",) else vx) for kx, vx in k.items()}
            getattr(g, name)(*a, **k)
        elif kind == "set":
            u = units.get(e[1])
            if u is not None: setattr(u, e[2], e[3])
    pol = r["pol"]
    if r["src"] != s.sources:                                   # a policy was installed or removed by a command
        for name in list(s.policies):
            if name not in r["src"]: s.policies.pop(name, None); s.sources.pop(name, None)
        for name, (code, every) in r["src"].items():
            if s.sources.get(name) != (code, every): s.set_policy(name, code, every)
    for name in list(s.policies):
        if name not in pol: s.policies.pop(name, None)
    for name, sc in s.policies.items():
        p = pol.get(name)
        if p is None: continue
        sc["mem"] = p["mem"]; sc["ms"] = p["ms"]; sc["calls"] = p["calls"]; sc["err"] = p["err"]
        sc["fn"].__globals__.update(p["glob"])
    s.candidates = r["cand"]
    s.__dict__.update(r["state"])
