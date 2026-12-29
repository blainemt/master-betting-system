#!/usr/bin/env python3
"""Summarise ladder_tail_comps.jsonl and ladder_shadow_rows.jsonl (beside this file)."""
import json
import os
from collections import defaultdict

here = os.path.dirname(os.path.abspath(__file__))
C = [json.loads(l) for l in open(os.path.join(here, "ladder_tail_comps.jsonl"))]
R = [json.loads(l) for l in open(os.path.join(here, "ladder_shadow_rows.jsonl"))]

print("== market-implied vs engine tails (mean over games) ==")
g = defaultdict(list)
for c in C:
    g[(c["sport"], c["market"], c["dist"])].append(c)
for k, cs in sorted(g.items()):
    n = len(cs)
    m = lambda f: sum(c[f] for c in cs) / n
    up_gt = sum(1 for c in cs if c["mkt_upper"] > c["mkt_lower"])
    print(k, f"games={n}", f"mkt up/lo={m('mkt_upper')*100:.1f}/{m('mkt_lower')*100:.1f}",
          f"eng up/lo={m('eng_upper')*100:.1f}/{m('eng_lower')*100:.1f}",
          f"eng raw up/lo={m('eng_upper_raw')*100:.1f}/{m('eng_lower_raw')*100:.1f}", f"mkt up>lo {up_gt}/{n}")

print("== shadow rows ==")
g = defaultdict(list)
for r in R:
    g[(r["sport"], r["market"], r["leg_class"], r["price_band"])].append(r)
for k, rs in sorted(g.items()):
    n = len(rs)
    m = lambda f: sum(r[f] for r in rs if r[f] is not None) / max(1, sum(1 for r in rs if r[f] is not None))
    fl = defaultdict(int)
    for r in rs:
        for f in r["flags"]:
            fl[f] += 1
    print(k, f"n={n}", f"mid={m('mid')*100:.1f}", f"ask={m('ask')*100:.1f}", f"engine={m('p_engine')*100:.1f}",
          f"formula={m('p_live_formula')*100:.1f}", f"mid-eng={m('gap_mid_minus_engine_pp'):+.2f}pp",
          f"formula-eng={m('gap_formula_minus_engine_pp'):+.2f}pp", dict(fl))
print("example row:")
print(json.dumps(next(r for r in R if r["sport"] == "nfl" and r["market"] == "total" and r["leg_class"] == "ceiling"), indent=None)[:1400])
