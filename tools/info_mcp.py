"""Optional information for a faction's agent, served as MCP tools (stdio, JSON-RPC 2.0, stdlib only).

    python3 tools/info_mcp.py <sections.json>

sections.json is written by tools/league.py for ONE faction just before its model is called, from that faction's own view
of the war, so the fog holds: {tool name: {"about": one line, "lines": [text lines]}}. Every tool takes an optional
`first` (line to start at, default 0), `count` (lines, default 60, at most 200) and `find` (keep only lines containing this text).
Nothing is pushed into the prompt: the agent asks for a section if it wants it.
"""
import json, sys


def main():
    sec = json.load(open(sys.argv[1], encoding="utf-8"))
    schema = dict(type="object", properties=dict(first=dict(type="integer", description="line to start at (default 0)"),
                                                 count=dict(type="integer", description="how many lines (default 60, at most 200)"),
                                                 find=dict(type="string", description="keep only lines containing this text, e.g. a province id like P1203")))
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw: continue
        try: m = json.loads(raw)
        except ValueError: continue
        mid = m.get("id"); meth = m.get("method", "")
        if mid is None: continue                                   # a notification: nothing to answer
        if meth == "initialize":
            res = dict(protocolVersion=m.get("params", {}).get("protocolVersion", "2024-11-05"), capabilities=dict(tools={}), serverInfo=dict(name="ridgeline", version="1"))
        elif meth == "tools/list":
            res = dict(tools=[dict(name=k, description="%s (%d lines)" % (v["about"], len(v["lines"])), inputSchema=schema) for k, v in sec.items()])
        elif meth == "tools/call":
            p = m.get("params", {}); a = p.get("arguments") or {}; v = sec.get(p.get("name"))
            if v is None: res = dict(content=[dict(type="text", text="no such section")], isError=True)
            else:
                rows = v["lines"]; head = rows[:1] if v.get("head") else []; rows = rows[len(head):]
                if a.get("find"): rows = [r for r in rows if str(a["find"]) in r]
                try: f = max(0, int(a.get("first", 0))); c = max(1, min(200, int(a.get("count", 60))))
                except (TypeError, ValueError): f, c = 0, 60
                out = head + rows[f:f + c]
                if f + c < len(rows): out.append("... %d more lines (ask again with first=%d)" % (len(rows) - f - c, f + c))
                res = dict(content=[dict(type="text", text="\n".join(out) or "nothing")])
        elif meth == "ping": res = {}
        else:
            sys.stdout.write(json.dumps(dict(jsonrpc="2.0", id=mid, error=dict(code=-32601, message="unknown method"))) + "\n"); sys.stdout.flush(); continue
        sys.stdout.write(json.dumps(dict(jsonrpc="2.0", id=mid, result=res)) + "\n"); sys.stdout.flush()


if __name__ == "__main__": main()
