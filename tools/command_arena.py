"""Command arena: how much does the commander's speed and attention decide a war?

A duel on the 300-province map, played from both seats on every seed (starts are unequal, so only the pair says
anything). Side A's orders can be run at another cadence (--every-a, hours between calls of tick(api)) and held to an
attention limit (--cap-a, troop orders per game day; 0 = none). Side B keeps the usual 6 hours and no limit.

  pypy3 tools/command_arena.py --a FILE --b FILE --seeds 1 2 --ticks 9216 --every-a 1 --cap-a 0 --out runs/arena/x.jsonl [--jobs 4]

Each line of the output is one game seen from side A: result, land, kills, assaults, and the command it took:
troop orders per day, how many of A's units ever got an order of their own, how many fights A was in at once.
No model is called: this is free.
"""
import json, os, sys, time
from multiprocessing import Pool
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from ridgeline.engine import small_game
from ridgeline.iface import Session, PolicyApi
from ridgeline import engine as E

_SRC = {"who": None}; _LOG = {}


def _instrument():
    """Counts every unit order the engine takes, and whether it came from the policy's own command lines or from a standing order the engine runs."""
    if getattr(E.Game, "_arena", False): return
    for name in ("order_move", "order_hold", "order_prepare", "order_fortify"):
        f = getattr(E.Game, name)
        def w(self, pid, ids, *a, _f=f, _n=name, **k):
            c = _LOG.setdefault((pid, _SRC["who"] or "standing"), [0, set()]); c[0] += len(ids); c[1].update(ids)
            return _f(self, pid, ids, *a, **k)
        setattr(E.Game, name, w)
    cmd = PolicyApi.cmd
    def c(self, line):
        _SRC["who"] = "policy"
        try: return cmd(self, line)
        finally: _SRC["who"] = None
    PolicyApi.cmd = c; E.Game._arena = True


def play(job):
    fa, fb, seed, seat, every_a, cap_a, ticks = job
    _instrument(); _LOG.clear()
    g = small_game(seed, max_ticks=ticks); sess = [Session(g, i) for i in range(2)]
    a, b = seat, 1 - seat
    r = sess[a].set_policy("main", open(fa, encoding="utf-8").read(), every=every_a); assert "installed" in r, r
    r = sess[b].set_policy("main", open(fb, encoding="utf-8").read(), every=6); assert "installed" in r, r
    sess[a].order_cap = cap_a
    t0 = time.time(); simul = []; tl = []; born = set()
    while not g.over:
        for s in sess: s.pre_tick()
        g.step()
        for u in g.punits[a].values(): born.add(u.id)
        n_in = 0
        for prov, bt in g.battles.items():
            if bt["side"] == a or (g.pos[prov] and any(u.owner == a for u in g.pos[prov])): n_in += 1
        simul.append(n_in)
        if g.tick % 24 == 0:
            tl.append([g.tick, g.owner.count(a), g.owner.count(b), len(g.punits[a]), len(g.punits[b]), n_in, sess[a].orders_by_day.get(g.tick // 24 - 1, 0)])
    bl = g.battle_log
    def side(pid):
        x = [e for e in bl if e["side"] == pid and e.get("aimed")]; y = [e for e in bl if e["side"] == pid]
        return dict(assaults=len(x), won=sum(e["won"] for e in x), multi_dir=sum(1 for e in x if e["dirs"] > 1), prepared=sum(1 for e in x if e["att_bonus"] > 0),
                    episodes=len(y), took=sum(e["won"] for e in y), loss=sum(e["att_loss"] for e in y), dealt=sum(e["def_loss"] for e in y))
    days = max(1, g.tick // 24); od = sess[a].orders_by_day
    pol = _LOG.get((a, "policy"), [0, set()]); st = _LOG.get((a, "standing"), [0, set()])
    sc = sess[a].policies.get("main")
    return dict(a=os.path.basename(os.path.dirname(fa)) + "/" + os.path.basename(fa), b=os.path.basename(os.path.dirname(fb)) + "/" + os.path.basename(fb),
                seed=seed, seat=seat, every_a=every_a, cap_a=cap_a, ticks=g.tick, won=int(g.winner == a), lost=int(g.winner == b),
                prov=[g.owner.count(a), g.owner.count(b)], units=[len(g.punits[a]), len(g.punits[b])], kills=[g.players[a].kills, g.players[b].kills],
                attack=[side(a), side(b)],
                troop_orders_per_day=round(sum(od.values()) / days, 1), troop_orders_max_day=max(od.values()) if od else 0,
                refused_by_cap=sum(v for k, v in sess[a].rejects.items() if "order limit" in k),
                unit_orders=dict(policy=pol[0], standing=st[0]), units_ever=len(born), units_given_own_order=len(pol[1] & born),
                fights_at_once=dict(max=max(simul) if simul else 0, mean=round(sum(simul) / max(1, len(simul)), 2)),
                policy_ms=round(sc["ms"] / max(1, sc["calls"]), 2) if sc else None, policy_err=(sc or {}).get("err") if sc else "removed",
                land_lost={"%s%s" % (c, (" to " + t) if t else ""): n for (c, t), n in getattr(g.players[a], "lost_land", {}).items()},
                refusals=sorted(sess[a].rejects.items(), key=lambda kv: -kv[1])[:8], counters=dict(sess[a].counters),
                secs=round(time.time() - t0), timeline=tl)


def main():
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    seeds = []
    if "--seeds" in a:
        i = a.index("--seeds") + 1
        while i < len(a) and not a[i].startswith("--"): seeds.append(int(a[i])); i += 1
    seeds = seeds or [1, 2]
    fa, fb = opt("--a", None), opt("--b", None); out = opt("--out", "runs/arena/arena.jsonl"); ticks = int(opt("--ticks", 9216))
    evs = [int(x) for x in opt("--every-a", "6").split(",")]; caps = [int(x) for x in opt("--cap-a", "0").split(",")]
    jobs = [(fa, fb, s, seat, e, c, ticks) for e in evs for c in caps for s in seeds for seat in (0, 1)]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with Pool(int(opt("--jobs", 4))) as pool:
        for r in pool.imap_unordered(play, jobs):
            with open(out, "a") as fh: fh.write(json.dumps(r) + "\n")
            print("seed %d seat %d every %d cap %d: %s prov %d-%d kills %d-%d orders/day %.1f fights at once max %d" % (
                r["seed"], r["seat"], r["every_a"], r["cap_a"], "WON" if r["won"] else "lost" if r["lost"] else "open", r["prov"][0], r["prov"][1],
                r["kills"][0], r["kills"][1], r["troop_orders_per_day"], r["fights_at_once"]["max"]), flush=True)


if __name__ == "__main__":
    main()
