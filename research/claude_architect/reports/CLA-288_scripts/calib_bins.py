#!/usr/bin/env python3
"""Reliability table from wf_legs.jsonl: hit rate by claimed-probability bin, per model, per (market, sport, class)."""
import json
import os
from collections import defaultdict

here = os.path.dirname(os.path.abspath(__file__))
BINS = [(0.0, 0.85), (0.85, 0.88), (0.88, 0.91), (0.91, 0.94), (0.94, 0.97), (0.97, 1.01)]
KEEP = {("total", "nfl"), ("total", "mlb"), ("spread", "nfl"), ("total", "ncaab"), ("spread", "ncaab")}
cells = defaultdict(lambda: [0, 0.0, 0])
seasons = defaultdict(lambda: defaultdict(lambda: [0, 0.0, 0.0, 0]))
for line in open(os.path.join(here, "wf_legs.jsonl")):
    r = json.loads(line)
    if (r["market"], r["sport"]) not in KEEP:
        continue
    for m in ("pF", "pV1", "pV3"):
        p = r[m]
        for lo, hi in BINS:
            if lo <= p < hi:
                c = cells[(r["market"], r["sport"], r["leg_class"], m, lo)]
                c[0] += 1
                c[1] += p
                c[2] += r["hit"]
                break
    if r["q"] == 0.90 and (r["market"], r["sport"]) in {("total", "nfl"), ("total", "mlb")}:
        s = seasons[(r["sport"], r["leg_class"])][r["season"]]
        s[0] += 1
        s[1] += (r["pV3"] - r["hit"]) ** 2
        s[2] += (r["pF"] - r["hit"]) ** 2
        s[3] += r["hit"]
cur = None
for k in sorted(cells):
    mk, sp, lc, m, lo = k
    if (mk, sp, lc) != cur:
        cur = (mk, sp, lc)
        print("==", mk, sp, lc)
    n, ps, h = cells[k]
    if n >= 30:
        print(f"  {m:4} bin>={lo:.2f}: n={n:5} claim={ps/n*100:5.1f} hit={h/n*100:5.1f} gap={(h/n-ps/n)*100:+5.1f}")
print("== per-season Brier at q=0.90 (V3 minus formula, x1e4); seasons where V3 wins ==")
for k, d in sorted(seasons.items()):
    wins = sum(1 for s in d.values() if s[1] < s[2])
    print(k, f"{wins}/{len(d)} seasons", {sea: round((v[1] - v[2]) / v[0] * 1e4, 1) for sea, v in sorted(d.items())})
