"""Answers the questions a war elsewhere puts for its local:<name> factions, through a git branch used as a mailbox.

The war (for example in the cloud) writes asks/<id>.req.json (keys id, model, system, prompt; optionally asks/<id>.info.json with the
optional information) on the branch `mailbox`. This script, left running on the machine that serves the local model, fetches the branch
every --every seconds, sends each unanswered question to the local model (league.ask_local: waits for a busy server, fits the context,
closes an open fence) and commits the answer as asks/<id>.ans.txt. When the model cannot answer, the answer is KEEP (the old file runs on).

The text of a question is only ever given to the model as input; nothing in it is run here.

  python3 tools/mailbox_answer.py --dir runs/_mailbox [--remote origin-url] [--branch mailbox] [--every 20] [--jobs 16] [--model qwen4-35b-a3b-fp8]
"""
import json, os, re, subprocess, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import league as LG

ID = re.compile(r"^[A-Za-z0-9_.-]{1,120}$")


def log(*a):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def git(d, *a, check=True):
    r = subprocess.run(["git", "-C", d] + list(a), capture_output=True, text=True)
    if check and r.returncode: raise RuntimeError("git %s: %s" % (" ".join(a), (r.stderr or r.stdout)[-400:]))
    return r


def main():
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    d = os.path.abspath(opt("--dir", os.path.join(os.path.dirname(HERE), "runs", "_mailbox"))); br = opt("--branch", "mailbox")
    remote = opt("--remote", subprocess.run(["git", "-C", HERE, "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip())
    every = float(opt("--every", 20)); model = opt("--model", "qwen4-35b-a3b-fp8"); pool = ThreadPoolExecutor(int(opt("--jobs", 16)))
    done = {}            # id -> answer text, kept here too so that an answer whose push failed is committed again
    busy = {}            # id -> future
    if not os.path.isdir(os.path.join(d, ".git")):
        subprocess.run(["git", "init", "-q", d], check=True); git(d, "remote", "add", "origin", remote)
    log("mailbox %s branch %s, model %s, every %gs" % (remote, br, model, every))

    def answer(k):
        base = os.path.join(d, "asks", k)
        try:
            with open(base + ".req.json", encoding="utf-8") as fh: q = json.load(fh)
            if not isinstance(q, dict) or not isinstance(q.get("system"), str) or not isinstance(q.get("prompt"), str): raise ValueError("a question needs system and prompt as text")
            info = None
            if os.path.exists(base + ".info.json"):
                with open(base + ".info.json", encoding="utf-8") as fh: raw = json.load(fh)
                info = {str(s): dict(about=str(v.get("about", "")), lines=[str(x) for x in v.get("lines", [])]) for s, v in raw.items() if isinstance(v, dict)}
            t0 = time.time(); text, _ = LG.ask_local(model, q["system"], q["prompt"], info)
            log("answered %s in %.0fs (%d chars)" % (k, time.time() - t0, len(text)))
            return text if text.strip() else "KEEP"
        except Exception as ex:
            log("no answer for %s (%s: %s): KEEP" % (k, type(ex).__name__, str(ex)[:300]))
            return "KEEP"

    while True:
        try:
            git(d, "rebase", "--abort", check=False)          # a pull of an earlier round that stopped half way
            r = git(d, "fetch", "-q", "origin", br, check=False)
            if r.returncode:
                time.sleep(every); continue                   # the branch is not there yet (or the network is down): try again
            git(d, "checkout", "-q", "-B", br, "FETCH_HEAD"); git(d, "reset", "-q", "--hard", "FETCH_HEAD")
            ask_dir = os.path.join(d, "asks"); names = os.listdir(ask_dir) if os.path.isdir(ask_dir) else []
            for f in names:
                if not f.endswith(".req.json"): continue
                k = f[:-9]
                if not ID.match(k) or k + ".ans.txt" in names or k in busy or k in done: continue
                busy[k] = pool.submit(answer, k); log("asked %s" % k)
            for k in [k for k, fu in busy.items() if fu.done()]: done[k] = busy.pop(k).result()
            new = [k for k in done if not os.path.exists(os.path.join(ask_dir, k + ".ans.txt"))]
            if new:
                for k in new:
                    with open(os.path.join(ask_dir, k + ".ans.txt"), "w", encoding="utf-8") as fh: fh.write(done[k])
                git(d, "add", *["asks/%s.ans.txt" % k for k in new])
                git(d, "-c", "user.name=ridgeline-mailbox", "-c", "user.email=mailbox@localhost", "commit", "-q", "-m", "answers: " + " ".join(new)[:200])
                for i in range(4):
                    if git(d, "push", "-q", "origin", "HEAD:" + br, check=False).returncode == 0: log("pushed %s" % " ".join(new)); break
                    git(d, "pull", "-q", "--rebase", "origin", br, check=False); time.sleep(2 * (i + 1))
                else: log("push failed; tried again next round")
        except Exception: log("round failed: " + traceback.format_exc()[-600:])
        time.sleep(every)


if __name__ == "__main__":
    main()
