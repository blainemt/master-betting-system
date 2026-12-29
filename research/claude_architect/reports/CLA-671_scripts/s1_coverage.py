"""CLA-671 s1: coverage of candidate leg panels by date (counts only; no Dec 27+ outcomes read)."""
import json, collections

R = "/workspace/master-betting/research/claude_architect/reports/"
for path, dk, yk, lk in [
    ("CLA-650_scripts/j650.jsonl", "d", "y", "lead"),
    ("CLA-644_scripts/j644.jsonl", "d", "y", None),
    ("CLA-641_scripts/tl_lead.jsonl", "d", "hit", "lead"),
    ("CLA-641_scripts/pl_join.jsonl", "d", "hit", "lead"),
]:
    c = collections.Counter(); cl = collections.Counter(); keys = None
    for line in open(R + path):
        r = json.loads(line)
        keys = keys or sorted(r.keys())
        d = str(r.get(dk))[:10]
        if d >= "2026-12-27":
            c["SEALED_ROWS(not read)"] += 1
            continue
        if d >= "2026-12-20":
            c[d] += 1
            if lk and r.get(lk) is not None and r[lk] < 0:
                cl[d] += 1
    print(path, keys)
    print("  rows", sorted(c.items()))
    print("  in-play", sorted(cl.items()))
