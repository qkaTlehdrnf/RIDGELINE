"""Play one war with the factions' policies (no model calls) and record it twice over:
  <out>.rlr   the full replay for the WebGL viewer and tools/make_video.mjs (written by tools/record_replay.py's Recorder)
  <out>.json  a small side file for the phone page (tools/make_mobile.py): depots, pacts and real attacks over time

  python tools/record_war.py --seed 1 --hours 2400 --pol-dir runs/league_world [--gen N] --out runs/replays/war
--gen N: use each faction's genN.py (or its newest one below N) instead of the newest.
"""
import json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
from ridgeline import data as D
from ridgeline import ages as A
from ridgeline.engine import Game
from ridgeline.iface import Session
from record_replay import Recorder as _Recorder


class Recorder(_Recorder):
    """The replay format stores who fires at whom as 16-bit unit indexes. In a very long war the unit count can pass
    65,535; shots that involve a unit beyond that index are left out of the replay (the units themselves are all kept)."""
    def _shots(self, units, pos):
        return [(a, b) for a, b in _Recorder._shots(self, units, pos) if a < 65536 and b < 65536]


def main():
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    seed = int(opt("--seed", 1)); hours = int(opt("--hours", 2400)); out = opt("--out", "runs/replays/war"); pol = opt("--pol-dir", "runs/league_world"); top = int(opt("--gen", 10 ** 6)); every = int(opt("--every", 1))
    from ridgeline.worldgen import gen_world
    if "--calendar" in a: A.set_calendar(int(opt("--calendar", 9216)))      # game hours that stand for the 2,000 years (default 9216)
    if opt("--curve", "") in A.CURVES: A.set_curve(opt("--curve", ""))                      # the years pass unevenly: early centuries in big steps, the last ones in detail
    import league as LG
    factions = tuple(w[0] for w in D.WORLD); bm = os.path.join(ROOT, "policies", "model.json"); used = []
    ck = out + ".ckpt"; back = None; rw = None            # the war is written to disk every 2,400 hours; started again with the same command it goes on from there
    if os.path.exists(ck) and os.path.exists(out + ".rlr"):
        g, sess, extra = LG._ckpt_load(ck); back = extra["play"]; rw = extra["more"]; used = rw["used"]; n = len(g.players); g.max_ticks = hours      # a war taken up again runs to the length asked for now
        print("war taken up again at hour %d" % g.tick, flush=True)
    else:
        g = Game(factions=factions, seed=seed, gmap=gen_world(seed, scale=1.0), max_ticks=hours); n = len(g.players); sess = [Session(g, i) for i in range(n)]
    for s in ([] if rw else sess):
        d = os.path.join(pol, g.players[s.pid].faction)
        gens = sorted(int(x[3:-3]) for x in os.listdir(d) if x.startswith("gen") and x.endswith(".py") and x[3:-3].isdigit() and int(x[3:-3]) <= top) if os.path.isdir(d) else []
        f = os.path.join(d, "gen%d.py" % gens[-1]) if gens else os.path.join(ROOT, "policies", "basic.py"); used.append(gens[-1] if gens else -1); s.set_policy("main", open(f, encoding="utf-8").read())
        if os.path.exists(bm): s.model = json.load(open(bm))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    t0 = time.time(); side = []; seen = 0
    cities = [p.id for p in g.provs if p.city and p.terrain != "water"]; city = []; links = []
    if rw:
        rec = object.__new__(Recorder); rec.__dict__.update(rw["rec"]); rec.g = g; rec.f = open(out + ".rlr", "r+b"); rec.f.seek(rw["off"]); rec.f.truncate()
        side = rw["side"]; seen = rw["seen"]; city = rw["city"]; links = rw["links"]
    else:
        rec = Recorder(g, out + ".rlr"); rec.frame()      # what each city yields a day, every 10 days: how big it is drawn
    def snap():
        nonlocal seen
        new = g.battle_log[seen:]; seen = len(g.battle_log); sea = {}; ships = [0] * n; air = [0] * n
        for u in g.units.values():
            dom = u.st["dom"]
            if dom == 1: ships[u.owner] += 1
            elif dom == 2: air[u.owner] += 1
            if u.prov >= g.sea0: k = "%d:%d:%d" % (u.prov, u.owner, 1 if dom == 1 else 2 if dom == 2 else 0); sea[k] = sea.get(k, 0) + 1
        sup = []
        for p in g.players:                                    # the border: units standing there against the units its inflow feeds
            nb = 0; nu = 0; hold = 0; over = 0
            for i in g.owned[p.id]:
                if not any(g.owner[b] >= 0 and g.owner[b] != p.id for b in g.provs[i].nbrs): continue
                k = sum(1 for u in g.pos[i] if u.owner == p.id); h = g.holds(p.id, i); nb += 1; nu += k; hold += h; over += k > h
            sup.append([nb, nu, hold, over])
        side.append(dict(t=g.tick, sup=sup, depots=[{str(d): round(v, 2) for d, v in p.depots.items()} if p.alive else {} for p in g.players],
                         building=[sorted(p.depot_build) for p in g.players], pacts=len(g.pacts),
                         dev=[round(sum(g.dev[i] for i in g.owned[p.id]), 1) for p in g.players], infra=[round(sum(g.infra[i] for i in g.owned[p.id]), 1) for p in g.players],
                         kills=[p.kills for p in g.players], losses=[p.losses for p in g.players], mkt={k: [int(v), round(g.market_price(k), 2)] for k, v in g.mkt.items()}, trade=[[round(p.trade["sold"]), round(p.trade["bought"])] for p in g.players], rspeed=[round(getattr(p, "rspeed", 1.0), 2) for p in g.players],
                         income=[round(p.income) for p in g.players], access=len(g.access) // 2, deals=len(g.deals), allies=len(g.allies) // 2,
                         era=[A.era_of(p) for p in g.players], known=[len(p.known) for p in g.players], ships=ships, air=air, sea=sea, seatr=[round(q.__dict__.get('sea_trade', {}).get('income', 0.0)) if q.alive else 0 for q in g.players],
                         pop=[int(p.pop) if p.alive else 0 for p in g.players], risings=[sum(v for (c_, t_), v in p.lost_land.items() if c_ == 'rising') for p in g.players], popw=int(sum(g.pop)), pol=["/".join(p.policy[k] for k in D.POLICIES) if p.alive else "" for p in g.players], over=[p.realm["over"] for p in g.players], free=sum(1 for i in range(g.sea0) if g.owner[i] < 0 and g.provs[i].terrain != "water"),
                         wars=sum(1 for (x, y) in g.hostile if g.war(x, y)), sat=[int(p.sat) for p in g.players],
                         attacks=sum(1 for b in new if b.get("aimed", 1) > 0), won=sum(1 for b in new if b.get("aimed", 1) > 0 and b.get("won"))))
    dump = lambda res, f=None: json.dump(dict(result=res, curve=A.CURVE, gens=used, cities=cities, city=city, links=links, side=side, falls=sorted(set((t, x) for p in g.players for t, k, x in p.events if k == "fall")),
                                      tech=[[(x["t"], x["line"]) for x in p.tech_log if x["line"] in A.TREE] for p in g.players], strikes=[(t, p.faction, x) for p in g.players for t, k, x in p.events if "issile hit" in x],
                                      spent=[{k: round(v) for k, v in p.spent.items()} for p in g.players], earned=[round(p.earned) for p in g.players],
                                      depot_events=[(t, p.faction, x) for p in g.players for t, k, x in p.events if k == "depot"]), open(f or out + ".json", "w"))
    part = lambda: dict(seed=seed, winner=None, ticks=g.tick, provinces=[len(g.owned[i]) for i in range(n)], alive=[p.alive for p in g.players])
    if not rw: snap()
    log = dict(cost=rw["cost"] if rw else 0.0)
    def more():
        rec.f.flush()
        return dict(rec={k: v for k, v in rec.__dict__.items() if k not in ("g", "f")}, off=rec.f.tell(), side=side, seen=seen, city=city, links=links, used=used, cost=log["cost"])
    def after():
        if g.tick % every == 0: rec.frame()
        if g.tick % 12 == 0: snap()
        if g.tick % 240 == 0: city.append([g.tick] + [int(round(g.prod[i])) for i in cities])
        if g.tick % 240 == 0:
            row = [x for a_ in range(g.sea0) for b_, l_ in g.lk[a_].items() if a_ < b_ for x in (a_, b_, l_)]
            if not links or links[-1][1:] != row: links.append([g.tick] + row)
        if g.tick % 2400 == 0: dump(part(), out + ".part.json")          # so that a long war can be looked at (and is not lost) before it ends
        if g.tick % 200 == 0: print("t%d units %d %.0fs" % (g.tick, len(g.units), time.time() - t0), flush=True)
    calls = int(opt("--calls", 0)); Session.CALL_EVERY = int(opt("--call-every", 0)); Session.CALL_MODE = opt("--call-mode", "ask")
    if calls or Session.CALL_EVERY:                                                    # the factions' models answer api.call_home during this war: this costs money
        from concurrent.futures import ThreadPoolExecutor
        LG.WORLD = 1.0; tag = opt("--tag", "war")
        for s in ([] if rw else sess): s.calls_left = calls
        Session.CALLS = calls; models = opt("--models", "").split(","); assert len(models) == n, "--calls needs --models with one model per faction"
        oc = LG.caller(factions, models, g, bm, log, pol, tag, ThreadPoolExecutor(int(opt("--jobs", 6))), float(opt("--call-budget", 100.0)), spent0=log["cost"])
        LG.play(None, factions, seed, bm, hours, None, oc, game=(g, sess), each=after, ckpt=ck, more=more, back=back)
        json.dump(dict(cost=log["cost"], passes=[getattr(s, "call_pass", 0) for s in sess], calls=[[g.players[s.pid].faction] + [list(c) for c in s.call_log] for s in sess]), open(out + ".calls.json", "w"), indent=1, ensure_ascii=False)
        print("calls cost $%.2f" % log["cost"], flush=True)
    else:
        LG.play(None, factions, seed, bm, hours, None, None, game=(g, sess), each=after, ckpt=ck, more=more, back=back)
    res = dict(seed=seed, winner=g.winner, ticks=g.tick, provinces=[len(g.owned[i]) for i in range(n)], alive=[p.alive for p in g.players])
    rec.close(res)
    dump(res)
    if os.path.exists(ck): os.remove(ck)
    print("wrote", out + ".rlr", out + ".json", res)


if __name__ == "__main__":
    main()
