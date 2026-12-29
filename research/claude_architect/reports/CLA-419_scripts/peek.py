"""Peek at the field layout of the reused extracts (read-only)."""
import json, sys
R = "/workspace/master-betting/research/claude_architect/reports/"
for f in ["CLA-140_scripts/feat140.jsonl", "CLA-230_scripts/tgt230.jsonl", "CLA-140_scripts/pg140.jsonl",
          "CLA-088_scripts/legs_u.jsonl", "CLA-236_scripts/fwd26_legs.jsonl"]:
    try:
        with open(R + f) as fh:
            line = fh.readline()
        d = json.loads(line)
        print("==", f)
        print(json.dumps(d)[:900])
    except Exception as e:
        print("==", f, "ERR", e)
