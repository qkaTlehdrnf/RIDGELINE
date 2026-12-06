"""Training traces: every time a faction's model is asked something, what it was asked and what it answered.

One JSON line per answer in <dir>/traces.jsonl, written by tools/league.py (policy writes and rewrites) and by
tools/record_war.py / league wars (mid-war calls). Long texts that repeat (the system prompt, the world briefing)
are stored once in <dir>/trace_blobs.jsonl and referenced by hash, so a league of 31 factions does not write the
same 50 KB briefing 31 times per generation.

A line: {t, kind: first|rewrite|call, model, faction, pid, gen, tag, tick, system: <hash>, prompt: [<hash>|text, ...],
answer, verdict: written|kept|rejected|failed, error, file, secs}. tools/ft/build_dataset.py joins these with the war
results in log.json / *.json to give each answer a measured outcome. Nothing here changes what any agent is shown.
"""
import hashlib, json, os, threading, time

DIR = None                    # set by league.main / record_war.main; None = recording off
META = {}                     # added to every line (record_war: which war file the calls belong to)
_lock = threading.Lock()
_seen = set()
BLOB_MIN = 2000               # texts at least this long are stored once and referenced by hash


def _load_seen():
    f = os.path.join(DIR, "trace_blobs.jsonl")
    if _seen_loaded.get(f): return
    _seen_loaded[f] = True
    if os.path.exists(f):
        for ln in open(f, encoding="utf-8"):
            try: _seen.add(json.loads(ln)["h"])
            except Exception: pass


def _blob(text):
    if len(text) < BLOB_MIN: return text
    h = "sha1:" + hashlib.sha1(text.encode("utf-8")).hexdigest()
    _load_seen()
    if h not in _seen:
        _seen.add(h)
        with open(os.path.join(DIR, "trace_blobs.jsonl"), "a", encoding="utf-8") as fh: fh.write(json.dumps(dict(h=h, text=text), ensure_ascii=False) + "\n")
    return h


_seen_loaded = {}


def split(prompt, *known):
    """The prompt as pieces whose concatenation is the prompt, cutting out the known long texts it contains (stored once)."""
    parts = [prompt]
    for k in known:
        if not k or len(k) < BLOB_MIN: continue
        out = []
        for p in parts:
            if p.startswith("sha1:") or k not in p: out.append(p); continue
            i = p.index(k); out += [x for x in (p[:i], k, p[i + len(k):]) if x]
        parts = out
    return parts


def record(kind, model, system, parts, answer, **meta):
    """parts: the prompt in pieces ("".join(parts) is the prompt sent; see split), or the prompt itself."""
    if not DIR: return
    if isinstance(parts, str): parts = [parts]
    try:
        with _lock:
            os.makedirs(DIR, exist_ok=True)
            row = dict(t=round(time.time(), 1), kind=kind, model=model, system=_blob(system), prompt=[_blob(p) for p in parts], answer=answer)
            row.update(META); row.update(meta)
            with open(os.path.join(DIR, "traces.jsonl"), "a", encoding="utf-8") as fh: fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception as ex:                 # recording must never stop a war
        print("trace not written: %s" % ex, flush=True)


def load(d):
    """All traces of a directory with the blobs put back: (rows, blobs)."""
    blobs = {}
    bf = os.path.join(d, "trace_blobs.jsonl")
    if os.path.exists(bf):
        for ln in open(bf, encoding="utf-8"):
            j = json.loads(ln); blobs[j["h"]] = j["text"]
    rows = []
    tf = os.path.join(d, "traces.jsonl")
    if os.path.exists(tf):
        for ln in open(tf, encoding="utf-8"):
            r = json.loads(ln)
            r["system"] = blobs.get(r["system"], r["system"])
            r["prompt"] = "".join(blobs.get(p, p) for p in r["prompt"])
            rows.append(r)
    return rows
