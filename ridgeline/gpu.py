"""Ridgeline with its unit state held on the GPU (torch). Same rules as engine.py (v14); the hourly loops over all units run
as batched kernels.

    from ridgeline.gpu import GGame
    g = GGame(factions=..., seed=..., gmap=..., max_ticks=..., device="cuda:1")      # a drop-in for engine.Game

Layout
- Store: every number of every unit is a column of a tensor on the device, indexed by the unit's slot. The device copy is
  the master copy.
- Views: g.units still holds one Python object per unit (a VUnit) for the rule code and the agents' policies. Reading a view
  is reading a copy that is brought up to date in one bulk transfer per column after the kernels; writing to a view marks
  the unit, and marked units go up in one scatter before the next kernel.
- Kernels (each can be switched off for comparison with GGame(kernels=...)): 'combat' (who fires at whom, damage,
  suppression, experience, contact). The rest of an hour is still the Python rule code of engine.py working on the views.

Not bit-identical to engine.py: sums are taken in another order and "the last unit to hit it" is not the same unit, so a
war agrees with the CPU engine statistically, not hour for hour (tools/gpu_check.py compares the two).
"""
import os
import random as _random
from collections import deque as _deque

import torch

from . import data as D
from .engine import Game, Unit

FLOAT = ("x", "y", "ox", "oy", "str", "rdy", "mor", "xp", "sup", "plan_b", "prog")
INT = ("id", "owner", "prov", "plan_t", "base", "last", "fighting", "hours", "born")
BOOL = ("contact", "dry", "supplied", "rout", "settled", "dig")
COLS = FLOAT + INT + BOOL
_SET = {k: getattr(Unit, k).__set__ for k in COLS + ("path", "st")}      # slot setters that bypass the marking
_TRACK = frozenset(COLS + ("path", "st", "group", "type"))
DCOLS = COLS + ("path", "st", "group", "type", "alive")          # what a write on the Python side can change
GPU_COLS = ("fighting", "contact", "hours", "xp", "sup", "str", "mor", "rdy", "dry", "plan_t", "plan_b", "supplied", "dig", "x", "y")   # columns the kernels write

# per stats-dict numbers the kernels read (one row per faction's version of a unit type)
ST = ("range", "dom", "va", "vs", "vg", "hard", "ap", "dfn", "atk", "supp", "pierce", "rough", "high", "spd", "climb", "fuel", "sight", "mp", "upkeep", "dig")
_OFFS = [(dx, dy) for dx in (-2, -1, 0, 1, 2) for dy in (-2, -1, 0, 1, 2)]


class VUnit(Unit):
    """A unit as the Python side sees it. Writes mark the unit for the next upload (see GGame._push)."""
    __slots__ = ("_s",)
    _G = None

    def __setattr__(self, k, v):
        Unit.__dict__[k].__set__(self, v) if k in _SET else object.__setattr__(self, k, v)
        if k in _TRACK:
            g = type(self)._G
            if g is not None: g._dcol[k].add(self)


class Store:
    """Device columns. Slots are handed out in order and not reused within a war."""

    def __init__(self, dev, cap=8192):
        self.dev = dev; self.cap = cap; self.n = 0
        f64, i64, b = torch.float64, torch.int64, torch.bool
        self.c = {}
        for k in FLOAT: self.c[k] = torch.zeros(cap, dtype=f64, device=dev)
        for k in INT + ("srow", "grp", "nxt", "nxt2"): self.c[k] = torch.full((cap,), -1 if k in ("plan_t", "nxt", "nxt2") else 0, dtype=i64, device=dev)
        for k in BOOL + ("alive", "hasp", "act"): self.c[k] = torch.zeros(cap, dtype=b, device=dev)
        self.views = []                                     # slot -> view

    def grow(self, need):
        if need <= self.cap: return
        cap = self.cap
        while cap < need: cap *= 2
        for k, t in self.c.items():
            nt = torch.zeros(cap, dtype=t.dtype, device=self.dev); nt[:self.cap] = t; self.c[k] = nt
        self.cap = cap


class _Marker:
    """g._dirty.add(u) / update(us): the unit changed in a way the column marks did not see (a path shortened in place)."""
    def __init__(self, g): self.g = g
    def add(self, u): self.g._dcol["path"].add(u)
    def update(self, us):
        for u in us: self.g._dcol["path"].add(u)


class StatTable:
    """One row of numbers per stats dict. Rebuilt when research changes stats in place (drill, fieldworks, industry...)."""

    def __init__(self, dev):
        self.dev = dev; self.row = {}; self.keep = []; self.t = None; self.sig = None

    def idx(self, st):
        r = self.row.get(id(st))
        if r is None: r = self.row[id(st)] = len(self.keep); self.keep.append(st); self.t = None
        return r

    def tensor(self):
        sig = tuple(tuple(st[k] for k in ST) for st in self.keep)
        if self.t is None or sig != self.sig:
            self.sig = sig; self.t = torch.tensor(sig, dtype=torch.float64, device=self.dev).reshape(-1, len(ST))
        return self.t


class GGame(Game):
    def __init__(self, *a, device=None, kernels=None, **k):
        dev = torch.device(device or os.environ.get("RIDGELINE_DEVICE") or ("cuda" if torch.cuda.is_available() else "cpu"))
        torch.set_num_threads(1)
        self.tdev = dev; self.S = Store(dev); self.stab = StatTable(dev); self._dcol = {k: set() for k in DCOLS}; self._gids = {}
        self._stale = set(); self._sessions = []; self.sync_every = 0; self._fresh = {}; self._child = False
        self._dirty = _Marker(self)
        self.kernels = set(("combat", "hour", "move", "capture") if kernels is None else kernels)
        self.engine = "gpu"; self.gstats = dict(hours=0, pushed=0)
        self.unit_cls = type("VU", (VUnit,), {"_G": self, "__slots__": ()})
        Game.__init__(self, *a, **k)
        self._static()

    # ------------------------------------------------------------ static province tables
    def _static(self):
        dev = self.tdev; P = self.provs; n = self.n; K = max(len(p.nbrs) for p in P) or 1
        nb = [[-1] * K for _ in range(n)]; es = [[False] * K for _ in range(n)]; er = [[False] * K for _ in range(n)]
        for p in P:
            for j, b in enumerate(p.nbrs): nb[p.id][j] = b; es[p.id][j] = b in p.sea; er[p.id][j] = b in p.river
        self.NB = torch.tensor(nb, dtype=torch.int64, device=dev); self.ESEA = torch.tensor(es, device=dev); self.ERIV = torch.tensor(er, device=dev)
        f = lambda v, dt=torch.float64: torch.tensor(v, dtype=dt, device=dev)
        self.PDFN = f([p.dfn for p in P]); self.PELEV = f([p.elev for p in P])
        self.PROUGH = f([p.terrain in D.ROUGH for p in P], torch.bool); self.PHIGH = f([p.terrain in D.HIGH for p in P], torch.bool)
        codes = list(D.UNITS); self.tcode = {c: i for i, c in enumerate(codes)}
        self.TROUGH = f([D.UNITS[c]["rough"] for c in codes]); self.THIGH = f([D.UNITS[c]["high"] for c in codes])
        self.S.c["tc"] = torch.zeros(self.S.cap, dtype=torch.int64, device=dev)
        self.TREC = self.tcode["rec"]
        Kc = max([len(p.coast) for p in P if p.id < self.sea0] or [1]) or 1
        co = [[-1] * Kc for _ in range(n)]
        for p in P:
            if p.id < self.sea0:
                for j, z in enumerate(p.coast): co[p.id][j] = z
        self.COAST = torch.tensor(co, dtype=torch.int64, device=dev)
        self.PCITY = f([p.city for p in P], torch.bool); self.PBIOME = f([bool(p.biome) for p in P], torch.bool)
        self.JUNG = torch.zeros(n, dtype=torch.bool, device=dev)
        if self.jungle: self.JUNG[torch.tensor(sorted(self.jungle), device=dev)] = True
        K2 = max(len(x) for x in self.nb2) or 1
        self.NB2 = torch.tensor([list(x) + [-1] * (K2 - len(x)) for x in self.nb2], dtype=torch.int64, device=dev)
        self.PCX = f([p.cx for p in P]); self.PCY = f([p.cy for p in P]); self.PCOST = f([float(p.cost) for p in P])
        m = self.map; self.GW = m.gw; self.GH = m.gh
        self.CELL = torch.tensor(m.cell, dtype=torch.int64, device=dev)
        self.SCELL = torch.tensor(self.seacell, dtype=torch.int64, device=dev) if self.seacell is not None else None
        self._lkdirty = True; self._pt = {}

    def _roads(self, prov):
        self._lkdirty = True; return Game._roads(self, prov)

    def ptabs(self):
        """Province/faction tables the kernels read, rebuilt when the Python side replaced or changed them."""
        dev = self.tdev; n = self.n; P = len(self.players); pt = self._pt
        if self._lkdirty or "LK" not in pt:
            lk = [[self.lk[a].get(b, 0) if b >= 0 else 0 for b in row] for a, row in enumerate(self.NB.tolist())]
            pt["LK"] = torch.tensor(lk, dtype=torch.int64, device=dev); self._lkdirty = False
        key = tuple(id(p.supplied) for p in self.players)
        if pt.get("supk") != key:
            m = torch.zeros((P, n), dtype=torch.bool, device=dev)
            for p in self.players:
                if p.supplied: m[p.id, torch.tensor(sorted(p.supplied), device=dev)] = True
            pt["SUP"] = m; pt["supk"] = key
        key = tuple(id(r) for r in self.searange)
        if pt.get("srk") != key:
            m = torch.zeros((P, n), dtype=torch.bool, device=dev)
            for i, r in enumerate(self.searange):
                if r: m[i, torch.tensor(sorted(r), device=dev)] = True
            pt["SR"] = m; pt["srk"] = key
        key = tuple(id(p.visible) for p in self.players)
        if pt.get("visk") != key:
            m = torch.zeros((P, n), dtype=torch.bool, device=dev)
            for p in self.players:
                if p.visible: m[p.id, torch.tensor(sorted(i for i in p.visible if 0 <= i < n), device=dev)] = True
            pt["VIS"] = m; pt["visk"] = key
        if pt.get("coldk") != id(self.cold):
            m = torch.zeros(n, dtype=torch.bool, device=dev)
            if self.cold: m[torch.tensor(sorted(self.cold), device=dev)] = True
            pt["COLD"] = m; pt["coldk"] = id(self.cold)
        pt["OWN"] = torch.tensor(self.owner, dtype=torch.int64, device=dev)
        pt["INFRA"] = torch.tensor(self.infra, dtype=torch.float64, device=dev)
        pt["FORT"] = torch.tensor(self.fort, dtype=torch.float64, device=dev)
        pt["STOCK"] = torch.tensor(self.stock, dtype=torch.float64, device=dev)
        return pt

    # ------------------------------------------------------------ store <-> views
    def _add(self, u):
        S = self.S
        if not isinstance(u, VUnit): return Game._add(self, u)
        S.grow(S.n + 1); object.__setattr__(u, "_s", S.n); S.views.append(u); S.n += 1
        Game._add(self, u)
        for d in self._dcol.values(): d.add(u)

    def _die(self, u, killer, shock=False):
        alive = u.id in self.units
        Game._die(self, u, killer, shock)
        if alive and u.id not in self.units: self._dcol["alive"].add(u)

    def _gid(self, owner, group):
        if not group: return 0
        k = (owner, group); g = self._gids.get(k)
        if g is None: g = self._gids[k] = len(self._gids) + 1
        return g

    def _push(self):
        """Python-side writes -> device: for each column, the units that wrote it (one scatter per column)."""
        if self._child: return
        S = self.S; dev = self.tdev; dc = self._dcol; units = self.units
        for k in COLS:
            vs = [u for u in dc[k] if hasattr(u, "_s")]; dc[k].clear()
            if not vs: continue
            I = torch.tensor([u._s for u in vs], dtype=torch.int64, device=dev); t = S.c[k]
            if k in INT: vals = [getattr(u, k) if getattr(u, k) is not None else -1 for u in vs]
            elif k in BOOL: vals = [bool(getattr(u, k)) for u in vs]
            else: vals = [getattr(u, k) for u in vs]
            t[I] = torch.tensor(vals, dtype=t.dtype, device=dev); self.gstats["pushed"] += len(vs)
        for k, fn in (("path", None), ("st", None), ("group", None), ("type", None), ("alive", None)):
            vs = [u for u in dc[k] if hasattr(u, "_s")]; dc[k].clear()
            if not vs: continue
            I = torch.tensor([u._s for u in vs], dtype=torch.int64, device=dev)
            if k == "path":
                S.c["hasp"][I] = torch.tensor([bool(u.path) for u in vs], dtype=torch.bool, device=dev)
                S.c["nxt"][I] = torch.tensor([u.path[0] if u.path else -1 for u in vs], dtype=torch.int64, device=dev)
                S.c["nxt2"][I] = torch.tensor([u.path[1] if len(u.path) > 1 else -1 for u in vs], dtype=torch.int64, device=dev)
            elif k == "st": S.c["srow"][I] = torch.tensor([self.stab.idx(u.st) for u in vs], dtype=torch.int64, device=dev)
            elif k == "group": S.c["grp"][I] = torch.tensor([self._gid(u.owner, u.group) for u in vs], dtype=torch.int64, device=dev)
            elif k == "type": S.c["tc"][I] = torch.tensor([self.tcode[u.type] for u in vs], dtype=torch.int64, device=dev)
            else: S.c["alive"][I] = torch.tensor([u.id in units and units[u.id] is u for u in vs], dtype=torch.bool, device=dev)

    def _pull(self, names, slots=None):
        """Device -> views for the given columns: all live slots (then those columns are no longer stale), or the given slots."""
        S = self.S; views = S.views
        full = slots is None
        if full: slots = torch.nonzero(S.c["alive"][:S.n]).squeeze(1)
        if slots.numel() == 0:
            if full: self._stale.difference_update(names)
            return
        sl = slots.tolist(); vs = [views[i] for i in sl]
        if not names: return
        cols = torch.stack([S.c[k][slots].to(torch.float64) for k in names]).tolist()      # one transfer for all columns
        for k, vals in zip(names, cols):
            if k in INT: vals = list(map(int, vals))
            elif k in BOOL: vals = list(map(bool, vals))
            _deque(map(_SET[k], vs, vals), maxlen=0)       # slot setters called from C: no Python loop per unit
        if full: self._stale.difference_update(names)

    def touch(self, us, cols=None):
        """Make the views of these units current (before Python rules read them); cols: only these columns."""
        st = self._stale if cols is None else self._stale.intersection(cols)
        if not st: return
        sl = list(set(u._s for u in us if hasattr(u, "_s")))
        if sl: self._pull(tuple(st), torch.tensor(sl, dtype=torch.int64, device=self.tdev))

    def sync(self):
        """Make every view current (before the agents look, and whenever a tool reads the whole state)."""
        if self._stale: self._pull(tuple(self._stale))

    def step(self):
        Game.step(self)
        t = self.tick
        if t % 120 == 0 or self.over or (self.sync_every and t % self.sync_every == 0): self.sync()
        elif self._stale:
            # the agents look next hour: only what their standing orders read is brought up to date here (policies read
            # their own units through unit_rows, and every order touches the units it is given, see _mine)
            if t % 6 == 3:
                us = [self.units[i] for s_ in self._sessions for st_ in (s_.front, s_.expand, s_.resting) for i in st_ if i in self.units]
                self.touch(us, ("str", "fighting", "plan_t", "contact", "dig"))
            if t % 2 == 1:                                   # the explore order looks at its own units every other hour
                self.touch([self.units[i] for s_ in self._sessions for i in s_.explore if i in self.units])

    _ORDER_COLS = ("plan_t", "plan_b", "fighting", "x", "y", "rdy")      # what the order code reads of a unit

    def _mine(self, pid, ids):
        us = Game._mine(self, pid, ids)
        if us and self._stale: self.touch_own(pid, self._ORDER_COLS)
        return us

    def touch_own(self, pid, cols=None):
        """Bring this faction's units up to date, once per hour (nothing on the device changes while the agents act)."""
        if not self._stale: return
        want = set(self._stale) if cols is None else self._stale.intersection(cols)
        f = self._fresh.get(pid)
        if f is None or f[0] != (self.tick, self._posv): f = self._fresh[pid] = [(self.tick, self._posv), set()]
        need = want - f[1]
        if need: self.touch(list(self.punits[pid].values()), tuple(need)); f[1].update(need)

    def unit_rows(self, sess):
        """PolicyApi.units for one faction, read from the device columns in one transfer (the views need not be current)."""
        if self._child: return None                          # (a forked agents' worker: no GPU; the views are current)
        g = self; pid = sess.pid; p = self.players[pid]; us = list(self.punits[pid].values())
        if not us: return []
        self._push()
        I = torch.tensor([u._s for u in us], dtype=torch.int64, device=self.tdev); c = self.S.c
        cols = ("str", "fighting", "supplied", "rdy", "plan_t", "xp", "mor", "sup", "plan_b", "dry", "dig")
        V = torch.stack([c[k][I].to(torch.float64) for k in cols]).tolist()
        S0 = self.sea0; fr = sess.front; ex = sess.expand; xp_ = sess.explore; stats = p.stats; out = []
        for u, st_, fi, su, rd, pl, xp, mo, sp, pb, dr, dg in zip(us, *V):
            fi = int(fi); pl = int(pl); path = u.path
            if u.rout: state = "routing"
            elif fi == 1: state = "assault"
            elif fi == 2: state = "pinned" if sp >= 50 else "defending"
            elif path: state = "moving"
            elif mo < D.MOR_SHAKEN: state = "shaken"
            elif pl >= 0: state = "preparing"
            elif dg: state = "digging"
            elif st_ < 60 or rd < 40: state = "refitting"
            else: state = "ready"
            st = u.st; i = u.id
            out.append(dict(id=i, type=u.type, prov=u.prov, str=st_, path=list(path), fighting=bool(fi), supplied=bool(su), group=u.group,
                            front=i in fr or i in ex, expand=i in ex, explore=i in xp_, rdy=rd, plan=pl, dom=st["dom"], base=u.base, at_sea=u.prov >= S0,
                            xp=xp, mor=mo, sup=sp, state=state, mark=st["mark"], old=st is not stats[u.type], bonus=pb, dry=bool(dr)))
        return out

    # what a faction believes about enemy units in a province: from per-province totals taken on the device
    def _agg(self):
        key = (self.tick, self._posv)
        if getattr(self, "_aggk", None) == key: return self._aggv
        self._push()
        S = self.S; c = S.c; n = S.n; P = len(self.players); dev = self.tdev
        L = torch.nonzero(c["alive"][:n]).squeeze(1)
        k = c["prov"][L] * P + c["owner"][L]
        uk, inv = torch.unique(k, return_inverse=True)
        cnt = torch.zeros(uk.numel(), dtype=torch.float64, device=dev).index_add_(0, inv, torch.ones(L.numel(), dtype=torch.float64, device=dev))
        st = torch.zeros(uk.numel(), dtype=torch.float64, device=dev).index_add_(0, inv, c["str"][L])
        ks, cs, ss = uk.tolist(), cnt.tolist(), st.tolist()
        C = {}; Sx = {}; TC = {}; TS = {}
        for kk, cv, sv in zip(ks, cs, ss):
            q, o = divmod(kk, P); C[kk] = cv; Sx[kk] = sv; TC[q] = TC.get(q, 0.0) + cv; TS[q] = TS.get(q, 0.0) + sv
        self._aggv = (C, Sx, TC, TS, P); self._aggk = key
        return self._aggv

    def estimate(self, pid, prov):
        if self._child: return Game.estimate(self, pid, prov)
        lvl = self.intel(pid, prov)
        if not lvl: return None
        C, Sx, TC, TS, P = self._agg(); kk = prov * P + pid
        ne = int(round(TC.get(prov, 0.0) - C.get(kk, 0.0)))
        if ne <= 0: return (lvl, {}, 0, 0)
        tot = TS[prov] - Sx.get(kk, 0.0)
        if lvl == 2:
            cc = {}
            for u in self.pos[prov]:
                if u.owner != pid: cc[u.type] = cc.get(u.type, 0) + 1
            return (2, cc, int(tot), ne)
        r = _random.Random((self.seed * 1000003 + pid * 7919 + prov * 131 + self.tick // 48) & 0xffffffff)
        est = max(50, int(round(tot * r.uniform(0.7, 1.3) / 50.0)) * 50)
        return (1, None, est, max(1, int(round(ne * r.uniform(0.7, 1.3)))))

    # the Python rules that read units in the middle of an hour: bring those units up to date first
    def _capture(self):
        if "capture" in self.kernels:
            from . import gpu_capture
            return gpu_capture.capture(self)
        if self._stale:
            self.sync()
            cand = set(); units = self.units; owner = self.owner
            for i in self.active:
                u = units.get(i)
                if u is not None and owner[u.prov] != u.owner and u.prov < self.sea0 and not u.st["dom"]: cand.add(u.prov)
            if cand:
                self.touch([u for q in cand for u in self.pos[q]], ("x", "y", "str", "rdy", "supplied"))
                self.touch([u for q in cand for b in self.provs[q].nbrs for u in self.pos[b]], ("mor", "xp"))      # a province that falls shakes its neighbours
        return Game._capture(self)

    def _close_assaults(self):
        if self._stale and self.assaults:
            self.touch([self.units[i] for ep in self.assaults.values() for i in list(ep["ids"]) + list(ep["dids"]) if i in self.units])
        return Game._close_assaults(self)

    def _strikes(self):
        if self._stale:
            self.touch([u for s_ in self.strikes if s_[0] <= self.tick + 1 for u in self.pos[s_[2]]])
        return Game._strikes(self)

    def _check_end(self):
        if self._stale and any(p.alive and not p.depots for p in self.players): self.sync()
        return Game._check_end(self)

    # ------------------------------------------------------------ the hour of every unit
    def _hourly(self):
        if "hour" not in self.kernels: self.sync(); return Game._hourly(self)
        self._push()
        from . import gpu_hour
        gpu_hour.hourly(self)

    def _move(self):
        if "move" in self.kernels:
            self._push()
            from . import gpu_move
            return gpu_move.move(self)
        self.sync(); Game._move(self)
        self._dirty.update(self.units[i] for i in self.active if i in self.units)      # paths were shortened in place

    # ------------------------------------------------------------ combat
    def _combat(self):
        if "combat" not in self.kernels:
            self.sync()
            for u in self.units.values(): self._rebucket(u)      # (the kernels do not keep the CPU's bucket grid)
            return Game._combat(self)
        self._push()
        from . import gpu_combat
        gpu_combat.combat(self)
