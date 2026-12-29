"""Print field names and value examples of the reused extracts (no databases)."""
import json, collections, sys
R = "/workspace/master-betting/research/claude_architect/reports/"
FILES = [
    "CLA-274_scripts/panel_trk26.jsonl",
    "CLA-359_scripts/placed_legs_d26.jsonl",
    "CLA-361_scripts/tickets.jsonl",
    "CLA-181_scripts/fills_sp.jsonl",
    "CLA-274_scripts/dabble_gap_legs_graded.jsonl",
    "CLA-191_scripts/mlb_nb_wf3.jsonl",
    "CLA-281_scripts/out/tail_nhl.jsonl",
]
for f in FILES:
    n = 0
    keys = collections.Counter()
    ex = {}
    with open(R + f) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            n += 1
            for k, v in r.items():
                keys[k] += 1
                if k not in ex:
                    s = json.dumps(v)
                    ex[k] = s[:60]
    print("==", f, "rows", n)
    for k, c in keys.items():
        print("  ", k, c, ex[k])
