#!/usr/bin/env python3
"""CLA-713 pass 4: unique-wave, valid-book, game-clustered stats for the pass-3 removal
reasons (STANDING / IN_PLAY / FLOOR / MOVED_S713 / KEPT), split into chronological halves."""
import json, os, sys
from collections import defaultdict

OUT = "/workspace/master-betting/research/claude_architect/reports/CLA-713_scripts"
sys.path.insert(0, OUT)
from cla713_pass3 import st, removed  # noqa: E402  (re-runs pass 3; deterministic)

rows = [json.loads(l) for l in open(os.path.join(OUT, "shadow_cla713_placed_legs.jsonl"))]
seen, ul = set(), []
for x in rows:
    k = (x["leg"], x["ts"][:16])
    if k in seen or x["p_use"] is None or x["bid"] is None or x["bid"] < 0.30 or x["width"] > 0.0801:
        continue
    seen.add(k)
    ul.append(dict(x, p=x["p_use"], g=x["game"]))
cells = defaultdict(list)
for x in ul:
    r = removed(x) or "KEPT"
    cells[r].append(x)
    cells[r + ("|h1" if x["d"] <= "2026-12-15" else "|h2")].append(x)
res = {k: st(v) for k, v in sorted(cells.items())}
json.dump(res, open(os.path.join(OUT, "results713_pass4.json"), "w"), indent=1)
print(json.dumps(res))
