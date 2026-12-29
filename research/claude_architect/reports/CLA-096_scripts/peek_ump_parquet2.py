"""CLA-096 re-run: schema of the starter box and Kalshi strikeout files next to the umpire game files. Read-only."""
import json
import os
from collections import Counter

import pyarrow.parquet as pq

D = "research/freebuff_runs/fbq529_work"
for f in ("box_starters_2023.parquet", "kalshi_k_meta_mapped.parquet", "kalshi_k_quotes.parquet"):
    t = pq.read_table(os.path.join(D, f))
    print("==", f, t.num_rows)
    print([(x.name, str(x.type)) for x in t.schema])
    for r in t.slice(0, 2).to_pylist():
        print(r)
for y in (2023, 2024, 2025, 2026):
    g = pq.read_table(os.path.join(D, "games_%d.parquet" % y)).to_pylist()
    b = pq.read_table(os.path.join(D, "box_starters_%d.parquet" % y)).num_rows
    reg = [r for r in g if r["game_type"] == "R" and r["status"] == "Final"]
    print(y, "games", len(g), "regular final", len(reg), "with ump", sum(1 for r in reg if r["hp_ump_id"]), "umps", len({r["hp_ump_id"] for r in reg}), "dates", min(r["official_date"] for r in reg), max(r["official_date"] for r in reg), "starter rows", b, "types", dict(Counter(r["game_type"] for r in g)))
p = "research/claude_architect/reports/CLA-086_scripts/mlb_feat.jsonl"
with open(p) as fh:
    r = json.loads(fh.readline())
print("mlb_feat keys:", list(r.keys()))
print(r)
