"""Look into a war that is still running: reads the checkpoint a league or recorded war writes every 2,400 hours and prints where the world stands
(people against Maddison, the largest realms, ages, integration, garrisons). Usage: pypy3 tools/ckpt_look.py runs/league_world/gen19_war_seed1.ckpt [calendar hours, default 57600] [curve, default month]"""
import os, sys, shutil, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import league as LG
from ridgeline import ages as A, data as D, society as SOC

REAL = ((1, 226), (1000, 267), (1500, 438), (1700, 603), (1820, 1042), (1900, 1547), (1950, 2518), (2000, 6048))


def real(y):
    for (y0, p0), (y1, p1) in zip(REAL, REAL[1:]):
        if y <= y1: return p0 * (p1 / float(p0)) ** ((max(y, y0) - y0) / float(y1 - y0))
    return REAL[-1][1]


def main(path, cal=57600, curve="month"):
    A.set_calendar(int(cal))
    if curve in A.CURVES: A.set_curve(curve)
    tmp = tempfile.mktemp(); shutil.copy(path, tmp); g, sess, extra = LG._ckpt_load(tmp); os.remove(tmp)
    y = A.year(g.tick); ps = [p for p in g.players if p.alive]; world = sum(p.pop for p in ps) / 1000.0; inc = sum(p.income for p in ps) or 1.0
    print("hour %d, year %d: %d of %d factions alive, %d units" % (g.tick, y, len(ps), len(g.players), sum(len(v) for v in g.pos.values()) if isinstance(g.pos, dict) else sum(len(v) for v in g.pos)))
    print("people %.0f million (Maddison about %.0f, x%.2f)" % (world, real(y), world / real(y)))
    print("ages: " + ", ".join("%s %d" % (A.ERAS[e], sum(1 for p in ps if A.era_of(p) == e)) for e in range(len(A.ERAS)) if any(A.era_of(p) == e for p in ps)))
    home = getattr(g, "home", None); sea0 = g.sea0
    print("faction      provs people(M) share income% age  assim over  foreign-unintegrated(M) provs  short-garrison  restless  wars")
    for p in sorted(ps, key=lambda p: -p.pop)[:12]:
        own = [i for i in g.owned[p.id] if i < sea0]; fo = [i for i in own if home and home[i] != p.id and g.integ[i] < 1.0]
        short = sum(1 for i in fo if sum(1 for u in g.pos[i] if u.owner == p.id and u.type != "rec") < SOC.need(g, i, p))
        print("%-12s %5d %9.1f %4.0f%% %6.0f%% %-10s %.2f %.2f %10.1f %14d %12d %9d %5d" % (p.faction, len(own), p.pop / 1000.0, 100 * p.pop / 1000.0 / world, 100 * p.income / inc, A.ERAS[A.era_of(p)],
              p.realm.get("assim", 1.0), p.realm.get("over", 0.0), sum(g.pop[i] for i in fo) / 1000.0, len(fo), short, sum(1 for i in own if g.unrest[i] >= 0.5), sum(1 for q in ps if q.id != p.id and g.war(p.id, q.id))))
    dead = [p.faction for p in g.players if not p.alive]
    if dead: print("fallen: " + ", ".join(dead))


if __name__ == "__main__": main(*sys.argv[1:4])
