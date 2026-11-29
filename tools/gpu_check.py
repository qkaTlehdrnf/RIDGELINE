"""Compare the GPU engine with the CPU engine on the same wars: same policies, same seeds, statistics side by side.

  python tools/gpu_check.py run --engine cpu|gpu --seed 1 --hours 1500 --out runs/gpu_check/cpu_1.json [--device cuda:1]
  python tools/gpu_check.py compare runs/gpu_check/*.json

A run plays the league's newest policies (runs/league_world) and records, every 100 hours: provinces per faction, units,
losses and kills, assaults begun and won, land still free, mean readiness/morale/strength, seconds per hour.
"""
import json, os, sys, time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)


def run(a):
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    from ridgeline import data as D
    from ridgeline.engine import Game
    from ridgeline.iface import Session
    from ridgeline.worldgen import gen_world
    seed = int(opt("--seed", 1)); hours = int(opt("--hours", 1500)); eng = opt("--engine", "cpu"); pol = opt("--pol-dir", os.path.join(ROOT, "runs", "league_world"))
    f = tuple(w[0] for w in D.WORLD)
    if eng == "gpu":
        from ridgeline.gpu import GGame
        ks = opt("--kernels", None); ks = None if ks is None else set(x for x in ks.split(",") if x and x != "none")
        g = GGame(factions=f, seed=seed, gmap=gen_world(seed, scale=1.0), max_ticks=9216, device=opt("--device", None), kernels=ks)
    else: g = Game(factions=f, seed=seed, gmap=gen_world(seed, scale=1.0), max_ticks=9216)
    sess = [Session(g, i) for i in range(len(f))]
    causes = {}; od = type(g)._die
    def _die(self, u, killer, shock=False, _od=od):
        if u.id in self.units:
            fr = sys._getframe(1); k = "%s%s" % (fr.f_code.co_name, "+k" if killer is not None else "")
            causes[k] = causes.get(k, 0) + 1
        return _od(self, u, killer, shock)
    type(g)._die = _die
    dmgs = [0.0, 0, 0]; oc = type(g)._combat
    def _combat(self, _oc=oc):
        if hasattr(self, "sync"): self.sync()
        b = {u.id: u.str for u in self.units.values()}
        _oc(self)
        if hasattr(self, "sync"): self.sync()
        dmgs[0] += sum(max(0.0, b[i] - (self.units[i].str if i in self.units else 0.0)) for i in b); dmgs[1] += 1
        dmgs[2] += sum(1 for u in self.units.values() if u.fighting)
    if "--dmg" in a: type(g)._combat = _combat
    for s in sess:
        d = os.path.join(pol, g.players[s.pid].faction)
        gens = sorted(int(x[3:-3]) for x in os.listdir(d) if x.startswith("gen") and x.endswith(".py") and x[3:-3].isdigit())
        s.set_policy("main", open(os.path.join(d, "gen%d.py" % gens[-1]), encoding="utf-8").read()); s.model = json.load(open(os.path.join(ROOT, "policies", "model.json")))
    rows = []; t0 = time.time(); te = ta = 0.0; pe = pa = 0.0
    for h in range(1, hours + 1):
        t = time.time()
        for s in sess: s.pre_tick(); s.call_req = None
        t1 = time.time(); g.step(); te += time.time() - t1; ta += t1 - t
        if h % 100 == 0:
            if hasattr(g, "sync"): g.sync()
            us = list(g.units.values()); nu = max(1, len(us))
            bl = [b for b in g.battle_log if b.get("aimed", 1) > 0]
            rows.append(dict(h=h, units=len(us), provs=[g.owner.count(i) for i in range(len(f))], free=sum(1 for i in range(g.sea0) if g.owner[i] < 0 and g.provs[i].terrain != "water"),
                             losses=sum(p.losses for p in g.players), kills=sum(p.kills for p in g.players), assaults=len(bl), won=sum(1 for b in bl if b.get("won")),
                             rdy=sum(u.rdy for u in us) / nu, mor=sum(u.mor for u in us) / nu, str=sum(u.str for u in us) / nu,
                             fighting=sum(1 for u in us if u.fighting), causes=dict(causes), engine_s=te / h, agents_s=ta / h, wall=time.time() - t0, eng_100=(te - pe) / 100, agt_100=(ta - pa) / 100))
            pe, pa = te, ta
            print(json.dumps(dict(h=h, units=len(us), eng_100=rows[-1]["eng_100"], agt_100=rows[-1]["agt_100"], causes=causes, dmg_per_h=dmgs[0] / max(1, dmgs[1]), fighting_per_h=dmgs[2] / max(1, dmgs[1]))), flush=True); dmgs[:] = [0.0, 0, 0]
    os.makedirs(os.path.dirname(os.path.abspath(opt("--out", "x.json"))), exist_ok=True)
    json.dump(dict(engine=eng, seed=seed, rows=rows), open(opt("--out", "x.json"), "w"))


def compare(files):
    R = [json.load(open(f)) for f in files]
    keys = ("units", "free", "losses", "kills", "assaults", "won", "rdy", "mor", "str", "fighting", "engine_s", "agents_s")
    hs = sorted(set(r_["h"] for r in R for r_ in r["rows"]))
    for h in hs[::max(1, len(hs) // 5)] + [hs[-1]]:
        print("hour %d" % h)
        for r in R:
            row = next((x for x in r["rows"] if x["h"] == h), None)
            if row: print("  %-4s seed %d  " % (r["engine"], r["seed"]) + "  ".join("%s %s" % (k, ("%.3f" % row[k]) if isinstance(row[k], float) else row[k]) for k in keys)
                          + "  top5 %s" % sorted(row["provs"], reverse=True)[:5])


if __name__ == "__main__":
    if sys.argv[1] == "run": run(sys.argv[2:])
    else: compare(sys.argv[2:])
