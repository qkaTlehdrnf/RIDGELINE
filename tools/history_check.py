"""Compare a recorded war with our own history: people, ages, the sea, who holds what.

    pypy3 tools/history_check.py runs/replays/game01[.part].json [--curve month] [--calendar 57600]

Prints plain text; nothing is changed. Figures for our own history: Maddison (2010) world population,
and the dates the leading region came to each age (ages.py aims at these).
"""
import sys, os, json, argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ridgeline import ages, data as D

REAL_POP = ((1, 226), (1000, 267), (1500, 438), (1700, 603), (1820, 1042), (1900, 1547), (1950, 2518), (2000, 6048))
REAL_AGE = (0, 500, 1300, 1760, 1900, 1945, 1960)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--curve", default="month")
    ap.add_argument("--calendar", type=int, default=57600)
    a = ap.parse_args()
    with open(a.src) as f:
        d = json.load(f)
    ages.set_calendar(a.calendar)
    if a.curve:
        ages.set_curve(a.curve)
    side = d["side"]
    names = [w[0] for w in D.WORLD] if hasattr(D, "WORLD") else []
    n = len(side[-1]["era"])
    nm = lambda i: names[i] if i < len(names) else "P%d" % i
    yr = lambda t: ages.year_f(t)
    last = side[-1]
    print("record ends at hour %d (year %d)" % (last["t"], yr(last["t"])))

    print("\nworld people (millions), game against Maddison:")
    for y, real in REAL_POP:
        r = min(side, key=lambda s: abs(yr(s["t"]) - y))
        if abs(yr(r["t"]) - y) > 15:
            continue
        print("  %5d  game %6.0f  real %5d  x%.2f" % (y, r["popw"] / 1000.0, real, r["popw"] / 1000.0 / real))

    print("\nyear each age was first reached (leader / median of those that got there / how many), real date:")
    for e in range(1, 7):
        got = []
        for i in range(n):
            for s in side:
                if s["era"][i] >= e:
                    got.append((yr(s["t"]), i)); break
        if not got:
            print("  %-10s nobody" % ages.ERAS[e]); continue
        got.sort()
        print("  %-10s %5d (%s) / %5d / %2d   real %d" % (ages.ERAS[e], got[0][0], nm(got[0][1]), got[len(got) // 2][0], len(got), REAL_AGE[e]))

    print("\nthe sea: sea trade share of world income, warships, at:")
    top = 0
    for y in (500, 1000, 1500, 1700, 1800, 1900, 1950, 2000):
        r = min(side, key=lambda s: abs(yr(s["t"]) - y))
        if abs(yr(r["t"]) - y) > 15:
            continue
        inc = sum(r["income"]) or 1
        print("  %5d  sea trade %5.1f%%  warships %d  (factions with ships %d)" % (y, 100.0 * sum(r.get("seatr", [0])) / inc, sum(r["ships"]), sum(1 for x in r["ships"] if x)))
    top = max(sum(s["ships"]) for s in side)
    print("  most warships at once in the whole war: %d; sea battles recorded: %d" % (top, sum(1 for s in d.get("strikes") or [] if "sea" in str(s).lower())))

    print("\nshare of the world's people held by the largest faction:")
    for y in (500, 1000, 1500, 1800, 1900, 2000):
        r = min(side, key=lambda s: abs(yr(s["t"]) - y))
        if abs(yr(r["t"]) - y) > 15:
            continue
        i = max(range(n), key=lambda k: r["pop"][k])
        alive = sum(1 for x in r["pop"] if x > 0)
        print("  %5d  %-10s %4.0f%% of people, %4.0f%% of income; factions alive %d; wars %s, pacts %s" % (
            y, nm(i), 100.0 * r["pop"][i] / max(1, sum(r["pop"])), 100.0 * r["income"][i] / max(1, sum(r["income"])), alive, r.get("wars"), r.get("pacts")))

    print("\nfalls:")
    for t, text in d.get("falls") or []:
        print("  %5d  %s" % (yr(t), text))
    res = d.get("result") or {}
    if res.get("provinces"):
        pr = res["provinces"]
        if isinstance(pr, dict):
            pr = list(pr.items())
        else:
            pr = [(nm(i), v) for i, v in enumerate(pr)]
        pr = sorted(pr, key=lambda kv: -kv[1])
        print("\nprovinces at the end: " + ", ".join("%s %d" % kv for kv in pr if kv[1]))
    kills = sum(last["kills"]); print("\nunits lost in the whole war: %d; aimed attacks %s, won %s" % (sum(last["losses"]), last.get("attacks"), last.get("won")))


if __name__ == "__main__":
    main()
