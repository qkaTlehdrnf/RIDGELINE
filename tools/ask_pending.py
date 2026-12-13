"""Lists the questions waiting in an RL_ASK_DIR (tools/league.py ask_file): id, model, size, for processes that still run.  python3 tools/ask_pending.py <dir>"""
import glob, json, os, sys

d = sys.argv[1]
for f in sorted(glob.glob(os.path.join(d, "*.req.json"))):
    b = f[:-9]
    if os.path.exists(b + ".ans.txt"): continue
    r = json.load(open(f, encoding="utf-8"))
    if not os.path.exists("/proc/%d" % r["pid"]): continue
    for nm in ("system", "prompt"):                                        # the plain-text copies, if the asking process did not write them
        if not os.path.exists(b + "." + nm + ".txt"):
            with open(b + "." + nm + ".txt", "w", encoding="utf-8") as fh: fh.write(r[nm])
    print(r["id"], r["model"], len(r["system"]) + len(r["prompt"]), "info" if os.path.exists(b + ".info.json") else "-", r["prompt"][:90].replace("\n", " "))
