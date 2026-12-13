#!/bin/bash
# Waits up to $1 seconds (default 570) for a question in runs/asks or for the wars to end; prints what is pending and where the runs stand.
cd "$(dirname "$0")/.."; n=${1:-570}; t=0
while [ $t -lt $n ]; do
  p="$(python3 tools/ask_pending.py runs/asks 2>/dev/null)"
  if [ -n "$p" ]; then sleep 12; break; fi
  pgrep -f "pypy3 tools/(record_war|league).py" >/dev/null || break
  sleep 10; t=$((t+10))
done
python3 tools/ask_pending.py runs/asks 2>/dev/null | cut -c1-70
for f in runs/replays/game*.log runs/league_world/gen1[89].log runs/league_world/gen2?.log; do [ -f "$f" ] && echo "$f: $(tail -n 1 "$f" | cut -c1-150)"; done
echo "running: $(pgrep -f 'pypy3 tools/(record_war|league).py' | wc -l)"
