"""An agent writes an hourly commander for the command arena, looks at its games, and writes again.

  python3 tools/arena_rounds.py prepare R   # writes runs/arena/rounds/r<R>.system.txt and .prompt.txt (the question for the agent)
  (the agent answers into runs/arena/rounds/r<R>.ans.txt: reasoning, then the complete file in one ```python block)
  pypy3 tools/arena_rounds.py ingest R      # checks the file, plays the arena games (free), writes the review r<R>.report.txt

The agent is asked the way a faction agent is (tools/league.py): what it does is its own decision; the question carries
no strategy. What differs from the league: the file runs every game hour, and the war is a duel on the 300-province map.
"""
import json, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
D_ = os.path.join(ROOT, "runs", "arena", "rounds")
FACTION = "haedong"                                                       # the agent's seat name in the briefing
OPP = os.path.join(ROOT, "runs", "league_world", "germania", "gen25.py")   # the other side: orders written by another agent in the world league
SEEDS = (1, 2); TICKS = 9216; EVERY = 1

SYSTEM = """You command a faction in Ridgeline, a war game played by AI factions against each other. In these wars you play both starting seats (aurum and sable) in turn.

You do not move units by hand. You write your faction's orders: one Python file defining `def tick(api)`, which the engine runs for your side EVERY GAME HOUR for the whole war. What your faction does, and why, is entirely your decision: its aims, how it grows, where it fights or does not fight, how it uses its units, how often and how finely it gives orders. The rules of the world and everything your orders can see and do are described in the message. Nothing else is prescribed.

Technical limits: one file, no imports (the name `math` is available), plain Python builtins only, must define tick(api). An exception inside tick is caught and that call is lost; a policy that is slower than about 25 ms + 0.2 ms per unit per call on average is removed for the rest of the war. Orders go through api.cmd("...") in the command language of the rules; api.cmd returns the result text (starts with "ok" on success). There is no limit on how many orders you give.

Reply with your reasoning in at most 250 words, then the COMPLETE policy file in one ```python block, and nothing else."""


def world():
    import league as L
    from ridgeline.engine import small_game
    from ridgeline import data as D
    g = small_game(SEEDS[0], max_ticks=TICKS)
    t = L.world_text(g, 0, os.path.join(ROOT, "policies", "model.json"))
    t = t.replace("(tick(api) is called only when the hour is a multiple of 6, so api.t is always 0, 6, 12, ...; a test like api.t % 24 == 3 never fires)",
                  "(in these wars tick(api) is called every hour: api.t = 0, 1, 2, ...)")
    return t.replace("every 6 game hours", "every game hour").replace("every 6 hours", "every hour")


def prepare(r):
    os.makedirs(D_, exist_ok=True)
    L = [world(), "THE WAR: a duel on a map of about 300 provinces, %d game hours long, against one other faction whose orders were written by another agent. "
         "You play %d wars, each map from both starting seats. Your file is called every hour (api.t = 0, 1, 2, ...)." % (TICKS, 2 * len(SEEDS))]
    prev = os.path.join(D_, "r%d.report.txt" % (r - 1)); pf = os.path.join(D_, "r%d.py" % (r - 1))
    if r > 1 and os.path.exists(prev):
        L.append("YOUR LAST WARS\n" + open(prev, encoding="utf-8").read())
        L.append("YOUR CURRENT FILE\n```python\n" + open(pf, encoding="utf-8").read() + "\n```\nWrite your file for the next wars (you may keep, change or replace it).")
    else:
        L.append("This is before your first war. Write your faction's orders.")
    open(os.path.join(D_, "r%d.system.txt" % r), "w", encoding="utf-8").write(SYSTEM % dict(faction=FACTION))
    open(os.path.join(D_, "r%d.prompt.txt" % r), "w", encoding="utf-8").write("\n\n".join(L))
    print("wrote", os.path.join(D_, "r%d.prompt.txt" % r), sum(len(x) for x in L), "chars")


def report(rows):
    L = []
    for x in sorted(rows, key=lambda x: (x["seed"], x["seat"])):
        tl = x["timeline"]; marks = [tl[i] for i in range(0, len(tl), max(1, len(tl) // 8))] + [tl[-1]] if tl else []
        L.append("war seed %d seat %d: %s after %d hours. provinces you/them %d/%d, units %d/%d, units destroyed by you %d, by them %d." % (
            x["seed"], x["seat"], "WON" if x["won"] else "LOST" if x["lost"] else "undecided", x["ticks"], x["prov"][0], x["prov"][1], x["units"][0], x["units"][1], x["kills"][0], x["kills"][1]))
        a, b = x["attack"]
        L.append("  your attacks on provinces: %d (took %d; you lost strength %d, they lost %d), of them ordered in %d (took %d, from several sides %d, prepared %d); their attacks on you: %d (took %d; they lost strength %d, you lost %d)" % (
            a["episodes"], a["took"], a["loss"], a["dealt"], a["assaults"], a["won"], a["multi_dir"], a["prepared"], b["episodes"], b["took"], b["loss"], b["dealt"]))
        L.append("  over time (hour: your provinces/theirs, your units/theirs, fights you were in): " + "; ".join("%d: %d/%d, %d/%d, %d" % (m[0], m[1], m[2], m[3], m[4], m[5]) for m in marks))
        L.append("  troop orders per day %.1f (most in one day %d); fights at once max %d, mean %.1f; your file took %.1f ms per call%s" % (
            x["troop_orders_per_day"], x["troop_orders_max_day"], x["fights_at_once"]["max"], x["fights_at_once"]["mean"], x["policy_ms"] or 0, ("; ERROR: %s" % x["policy_err"]) if x["policy_err"] else ""))
        if x.get("land_lost"): L.append("  provinces you lost, by cause: " + ", ".join("%s %d" % kv for kv in sorted(x["land_lost"].items(), key=lambda kv: -kv[1])))
        if x.get("refusals"): L.append("  refused orders: " + "; ".join("%s x%d" % tuple(kv) for kv in x["refusals"]))
        if x.get("counters"): L.append("  your tallies (api.count): " + ", ".join("%s=%s" % kv for kv in sorted(x["counters"].items())))
    w = sum(x["won"] for x in rows); l = sum(x["lost"] for x in rows)
    return "Won %d, lost %d, undecided %d of %d wars.\n" % (w, l, len(rows) - w - l, len(rows)) + "\n".join(L)


def ingest(r):
    import league as L
    from command_arena import play
    txt = open(os.path.join(D_, "r%d.ans.txt" % r), encoding="utf-8").read()
    m = re.search(r"```python\n(.*?)```", txt, re.S)
    if not m: raise SystemExit("no ```python block in the answer")
    code = m.group(1); f = os.path.join(D_, "r%d.py" % r); open(f, "w", encoding="utf-8").write(code)
    from ridgeline import data as D
    fac = tuple(w[0] for w in D.WORLD)
    err = L.check(code, 0, ("aurum", "sable"), os.path.join(ROOT, "policies", "model.json"))
    if err: open(os.path.join(D_, "r%d.report.txt" % r), "w").write("Your file was rejected by the test run: %s" % err); raise SystemExit("rejected: " + err)
    from multiprocessing import Pool
    jobs = [(f, OPP, s, seat, EVERY, 0, TICKS) for s in SEEDS for seat in (0, 1)]
    with Pool(4) as p: rows = p.map(play, jobs)
    with open(os.path.join(D_, "r%d.games.jsonl" % r), "w") as fh:
        for x in rows: fh.write(json.dumps(x) + "\n")
    rep = report(rows); open(os.path.join(D_, "r%d.report.txt" % r), "w", encoding="utf-8").write(rep); print(rep)


if __name__ == "__main__":
    cmd, r = sys.argv[1], int(sys.argv[2])
    prepare(r) if cmd == "prepare" else ingest(r)
