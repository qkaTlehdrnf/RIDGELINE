"""The command arena with a live commander: the agent's file runs every hour, and every --live hours the war stops and the
agent itself looks at it and may give orders on the spot and/or send a new file.

  pypy3 tools/arena_live.py --a FILE --seed 1 --seat 0 --live 720 --out runs/arena/live/s1a0

Each stop writes <out>.ask<k>.system.txt / .prompt.txt and waits for <out>.ask<k>.ans.txt (written by the answering agent).
The answer may hold a ```orders block (command lines, run at once, as many as it likes) and a ```python block (the new
file; api.mem is kept), or the word KEEP. The result line is appended to <out>.jsonl like tools/command_arena.py's.
"""
import json, os, re, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import command_arena as CA
from ridgeline.engine import small_game
from ridgeline.iface import Session, PolicyApi

SYSTEM = """You command a faction in Ridgeline, a war game played by AI factions against each other. You wrote the orders file that runs for your side every game hour. The war is now stopped for you: you can look at it and act yourself.

What your faction does, and why, is entirely your decision. You may give orders on the spot (any command lines of the rules, as many as you like; they are run at once, in order, before the war goes on), you may replace your file, or both, or neither.

Reply with your reasoning in at most 150 words, then optionally one ```orders block (one command per line) and optionally one ```python block with the COMPLETE new file (api.mem is kept), or the single word KEEP. Nothing else."""


def _w(f, t):
    with open(f, "w", encoding="utf-8") as fh: fh.write(t)


def main():
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    fa = opt("--a", None); fb = opt("--b", os.path.join(ROOT, "runs", "league_world", "germania", "gen25.py")); seed = int(opt("--seed", 1)); seat = int(opt("--seat", 0))
    live = int(opt("--live", 720)); ticks = int(opt("--ticks", 9216)); out = opt("--out", "runs/arena/live/x"); wait = int(opt("--wait", 3 * 3600))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    CA._instrument(); CA._LOG.clear()
    g = small_game(seed, max_ticks=ticks); sess = [Session(g, i) for i in range(2)]; A, B = seat, 1 - seat
    assert "installed" in sess[A].set_policy("main", open(fa, encoding="utf-8").read(), every=1)
    assert "installed" in sess[B].set_policy("main", open(fb, encoding="utf-8").read(), every=6)
    s = sess[A]; tl = []; asks = []; born = set(); simul = []; k = 0; seen_bl = 0
    def window():
        nonlocal seen_bl
        new = g.battle_log[seen_bl:]; seen_bl = len(g.battle_log)
        mine = [e for e in new if e["side"] == A and e.get("aimed")]; theirs = [e for e in new if e["side"] == B and e.get("aimed")]
        return "assaults you launched %d (took %d); assaults on you %d (they took %d)" % (len(mine), sum(e["won"] for e in mine), len(theirs), sum(e["won"] for e in theirs))
    while not g.over:
        if g.tick and g.tick % live == 0 and g.players[A].alive:
            k += 1; b = "%s.ask%d" % (out, k)
            L = ["THE WAR IS STOPPED for you at hour %d of %d (day %d)." % (g.tick, ticks, g.tick // 24),
                 "SINCE YOUR LAST LOOK: " + window(),
                 "OVER TIME (hour: your provinces/theirs, your units/theirs, fights you were in, your troop orders that day): " + "; ".join("%d: %d/%d, %d/%d, %d, %d" % tuple(m) for m in tl[-12:]),
                 "LATEST EVENTS\n" + "\n".join("hour %d %s: %s" % (t_, k_, x_) for t_, k_, x_ in g.players[A].events[-25:]),
                 "FIGHTS YOU ARE IN NOW: " + json.dumps(PolicyApi(s, {}).battles)[:2500],
                 "WHAT YOUR FACTION SEES NOW\n" + s.obs("full")[:9000],
                 "YOUR CURRENT FILE\n```python\n%s\n```" % s.sources.get("main", ("", 1))[0],
                 "Your earlier stops: " + ("; ".join("hour %d: %s" % (t_, w_) for t_, w_ in asks) or "none")]
            for ext, body in ((".system.txt", SYSTEM), (".prompt.txt", "\n\n".join(L))):       # closed at once: PyPy does not write an unclosed file out in time
                with open(b + ext, "w", encoding="utf-8") as fh: fh.write(body)
            print("ASK %s hour %d" % (b, g.tick), flush=True); t0 = time.time()
            while not os.path.exists(b + ".ans.txt") and time.time() - t0 < wait: time.sleep(5)
            txt = open(b + ".ans.txt", encoding="utf-8").read() if os.path.exists(b + ".ans.txt") else "KEEP"
            did = []
            m = re.search(r"```orders\n(.*?)```", txt, re.S)
            if m:
                r = s.act(m.group(1)); did.append("%d order lines: %s" % (len([x for x in m.group(1).split("\n") if x.strip()]), r[:200].replace("\n", " | ")))
            m = re.search(r"```python\n(.*?)```", txt, re.S)
            if m:
                mem = s.policies["main"]["mem"] if "main" in s.policies else {}
                r = s.set_policy("main", m.group(1), every=1)
                if "installed" in r: s.policies["main"]["mem"] = mem; _w(b + ".py", m.group(1)); did.append("new file")
                else: did.append("new file refused: " + r[:120])
            asks.append((g.tick, "; ".join(did) or "kept")); print("  ->", asks[-1][1][:200], flush=True)
        for x in sess: x.pre_tick()
        g.step()
        for u in g.punits[A].values(): born.add(u.id)
        n_in = sum(1 for prov, bt in g.battles.items() if bt["side"] == A or (g.pos[prov] and any(u.owner == A for u in g.pos[prov])))
        simul.append(n_in)
        if g.tick % 24 == 0: tl.append([g.tick, g.owner.count(A), g.owner.count(B), len(g.punits[A]), len(g.punits[B]), n_in, s.orders_by_day.get(g.tick // 24 - 1, 0)])
    bl = g.battle_log
    def side(pid):
        x = [e for e in bl if e["side"] == pid and e.get("aimed")]; y = [e for e in bl if e["side"] == pid]
        return dict(assaults=len(x), won=sum(e["won"] for e in x), multi_dir=sum(1 for e in x if e["dirs"] > 1), prepared=sum(1 for e in x if e["att_bonus"] > 0),
                    episodes=len(y), took=sum(e["won"] for e in y), loss=sum(e["att_loss"] for e in y), dealt=sum(e["def_loss"] for e in y))
    od = s.orders_by_day; days = max(1, g.tick // 24); pol = CA._LOG.get((A, "policy"), [0, set()]); sc = s.policies.get("main")
    r = dict(a=fa, seed=seed, seat=seat, every_a=1, cap_a=0, live=live, ticks=g.tick, won=int(g.winner == A), lost=int(g.winner == B),
             prov=[g.owner.count(A), g.owner.count(B)], units=[len(g.punits[A]), len(g.punits[B])], kills=[g.players[A].kills, g.players[B].kills], attack=[side(A), side(B)],
             troop_orders_per_day=round(sum(od.values()) / days, 1), troop_orders_max_day=max(od.values()) if od else 0, refused_by_cap=0,
             unit_orders=dict(policy=pol[0]), units_ever=len(born), units_given_own_order=len(pol[1] & born),
             fights_at_once=dict(max=max(simul) if simul else 0, mean=round(sum(simul) / max(1, len(simul)), 2)),
             policy_ms=round(sc["ms"] / max(1, sc["calls"]), 2) if sc else None, policy_err=(sc or {}).get("err") if sc else "removed",
             refusals=sorted(s.rejects.items(), key=lambda kv: -kv[1])[:8], counters=dict(s.counters), asks=asks, timeline=tl)
    with open(out + ".jsonl", "a") as fh: fh.write(json.dumps(r) + "\n"); print("DONE", json.dumps({k_: r[k_] for k_ in ("won", "lost", "prov", "kills")}), flush=True)


if __name__ == "__main__":
    main()
