"""Carries questions for a locally served model to the machine that serves it and the answers back, through the `mailbox` branch of the repository
(the two machines cannot reach each other directly).

  here (where the war runs):   python3 tools/mailbox.py carry <RL_LOCAL_DIR> <clone of the mailbox branch>
      every 20 s: new <id>.req.json in RL_LOCAL_DIR are committed to asks/ and pushed; asks/<id>.ans.txt that came back are copied into RL_LOCAL_DIR.
  there (next to the model):   python3 tools/mailbox.py serve <clone of the mailbox branch> [url] [model]
      every 20 s: fetch; each asks/<id>.req.json with no answer is put to the model (all at once), the answer is committed as asks/<id>.ans.txt and pushed.
"""
import glob, json, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor


def git(d, *a):
    return subprocess.run(["git", "-C", d] + list(a), capture_output=True, text=True)


def sync(d, msg):
    git(d, "add", "-A", "asks")
    if git(d, "status", "--porcelain").stdout.strip(): git(d, "commit", "-qm", msg)
    for _ in range(4):
        git(d, "pull", "-q", "--rebase", "origin", "mailbox")
        if git(d, "push", "-q", "origin", "HEAD:mailbox").returncode == 0: return True
        time.sleep(5)
    return False


def carry(src, d):
    os.makedirs(os.path.join(d, "asks"), exist_ok=True)
    while True:
        for f in glob.glob(os.path.join(src, "*.req.json")):
            k = os.path.basename(f)[:-9]; t = os.path.join(d, "asks", k + ".req.json")
            if not os.path.exists(t) and not os.path.exists(os.path.join(src, k + ".ans.txt")): shutil.copy(f, t)
        sync(d, "mailbox: questions")
        for f in glob.glob(os.path.join(d, "asks", "*.ans.txt")):
            k = os.path.basename(f)[:-8]; t = os.path.join(src, k + ".ans.txt")
            if os.path.exists(os.path.join(src, k + ".req.json")) and not os.path.exists(t):
                shutil.copy(f, t + ".tmp"); os.rename(t + ".tmp", t); print("answer", k, flush=True)
        time.sleep(20)


def serve(d, url, model):
    import urllib.request
    def one(f):
        q = json.load(open(f, encoding="utf-8"))
        try:
            body = json.dumps(dict(model=model or q["model"][6:], messages=[dict(role="system", content=q["system"]), dict(role="user", content=q["prompt"])], max_tokens=6000, temperature=0.7)).encode()
            with urllib.request.urlopen(urllib.request.Request(url.rstrip("/") + "/chat/completions", body, {"Content-Type": "application/json"}), timeout=1800) as fh:
                text = json.loads(fh.read().decode())["choices"][0]["message"].get("content") or "KEEP"
        except Exception as ex: text = "KEEP"; print("failed", f, ex, flush=True)
        with open(f[:-9] + ".ans.txt", "w", encoding="utf-8") as fh: fh.write(text)
    while True:
        git(d, "pull", "-q", "--rebase", "origin", "mailbox")
        todo = [f for f in glob.glob(os.path.join(d, "asks", "*.req.json")) if not os.path.exists(f[:-9] + ".ans.txt")]
        if todo:
            with ThreadPoolExecutor(len(todo)) as ex: list(ex.map(one, todo))
            sync(d, "mailbox: answers"); print("answered", len(todo), flush=True)
        time.sleep(20)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "carry": carry(a[1], a[2])
    elif a and a[0] == "serve": serve(a[1], a[2] if len(a) > 2 else "http://127.0.0.1:8091/v1", a[3] if len(a) > 3 else "")
    else: print(__doc__)
