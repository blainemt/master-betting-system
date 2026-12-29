"""Print first record and key list of the reusable referee extracts (read-only)."""
import json, os, sys
R = "/workspace/master-betting/research/claude_architect/reports"
FILES = sys.argv[1:] or [
    "CLA-148_scripts/nba_crew.jsonl", "CLA-148_scripts/nhl_crew.jsonl",
    "CLA-148_scripts/ncaab_crew.jsonl", "CLA-148_scripts/ncaab_g.jsonl",
    "CLA-341_scripts/gz.jsonl", "CLA-427_scripts/gt.jsonl",
    "CLA-344_scripts/g344.jsonl", "CLA-344_scripts/nba344.jsonl",
    "CLA-044_scripts/analysis_2027.jsonl",
]
for f in FILES:
    p = os.path.join(R, f)
    if not os.path.exists(p):
        print("MISSING", f); continue
    n = 0
    with open(p) as fh:
        first = None
        for line in fh:
            n += 1
            if first is None:
                first = line
    print("==", f, "rows", n)
    print(first[:900])
