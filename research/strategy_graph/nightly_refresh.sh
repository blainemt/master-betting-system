#!/bin/bash
# Nightly zero-token refresh of the strategy idea graph.
# Rebuilds graph.json and IDEAS.md, then commits only those two paths locally. Never pushes.
set -u
REPO=/workspace/master-betting
SG=research/strategy_graph
cd "$REPO" || exit 1
mkdir -p "$SG/logs"
LOG="$SG/logs/nightly_$(date +%Y%m%d).log"
exec >>"$LOG" 2>&1
echo "=== start $(date '+%Y-%m-%d %I:%M %p %Z')"
export TZ=America/Los_Angeles
/usr/bin/nice -n 10 /usr/bin/python3 "$SG/build_graph.py" >/dev/null || { echo "build_graph failed"; exit 1; }
/usr/bin/nice -n 10 /usr/bin/python3 "$SG/suggest.py" >/dev/null || { echo "suggest failed"; exit 1; }
# Only commit if one of the two output files changed.
if git diff --quiet -- "$SG/graph.json" "$SG/IDEAS.md" && git diff --cached --quiet -- "$SG/graph.json" "$SG/IDEAS.md"; then
  if git ls-files --error-unmatch "$SG/graph.json" >/dev/null 2>&1 && git ls-files --error-unmatch "$SG/IDEAS.md" >/dev/null 2>&1; then
    echo "no changes"; echo "=== end"; exit 0
  fi
fi
for p in "$SG/graph.json" "$SG/IDEAS.md"; do
  git ls-files --error-unmatch "$p" >/dev/null 2>&1 || git add -N -- "$p"
done
git commit --only -m "Nightly strategy graph refresh $(date '+%Y-%m-%d')" -- "$SG/graph.json" "$SG/IDEAS.md" && echo "committed $(git rev-parse --short HEAD)"
echo "=== end $(date '+%Y-%m-%d %I:%M %p %Z')"
