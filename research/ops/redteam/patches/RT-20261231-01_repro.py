#!/usr/bin/env python3
"""RT-20261231-01 repro: side-first gate passes legs with no side_first block and coin-flip main-line conviction.
Read-only: plain-file read of data/real_kalshi_combos.jsonl. Usage: python3 research/ops/redteam/patches/RT-20261231-01_repro.py [slate_date]"""
import json, sys
slate = sys.argv[1] if len(sys.argv) > 1 else "2026-12-30"
seen = set(); n = 0; missing = []; weak = []; neg = []
for line in open("data/real_kalshi_combos.jsonl"):
    try:
        d = json.loads(line)
    except Exception:
        continue
    if d.get("event") != "combo_fill" or not d.get("placed") or str(d.get("slate_date")) != slate:
        continue
    for g in d.get("legs") or []:
        k = (g.get("market_ticker") or g.get("ticker"), g.get("side"))
        if k in seen:
            continue
        seen.add(k); n += 1
        sf = g.get("side_first")
        if not isinstance(sf, dict):
            missing.append((d.get("tag"),) + k); continue
        c, e = sf.get("main_conviction"), sf.get("main_line_edge")
        if c is not None and c < 0.05:
            weak.append((d.get("tag"),) + k + (round(c, 4), sf.get("conviction_source")))
        if e is not None and e < 0:
            neg.append((d.get("tag"),) + k + (round(e, 4),))
print(f"slate {slate}: distinct placed leg-sides {n}; no side_first block {len(missing)}; main_conviction<0.05 {len(weak)}; main_line_edge<0 {len(neg)}")
for r in missing: print("NO_SIDE_FIRST", *r)
for r in weak: print("WEAK_CONV", *r)
for r in neg: print("NEG_MAIN_EDGE", *r)
