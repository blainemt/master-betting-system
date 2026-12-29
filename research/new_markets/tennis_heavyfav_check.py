#!/usr/bin/env python3
"""Stability check of the tennis heavy-favourite lead: favourite side with mid >= 0.90, one leg per match
(cheaper execution route), executable cost + taker fee, split by tier and by month."""
import sys, collections
from analyze_calib import load, side_rows, ev, boot
T = {"ATP tour": "KXATPMATCH", "WTA tour": "KXWTAMATCH", "ATP Challenger": "KXATPCHALLENGERMATCH", "ITF": "KXITFMATCH"}
allone = []
for name, s in T.items():
    rows = load(s); ct = {r["event"]: r["close_time"][:7] for r in rows}
    sr = [t for t in side_rows(rows) if t[3] >= 0.90]
    evb = {}
    for t in sr: evb.setdefault(t[2], []).append(t)
    one = [min(v, key=lambda t: t[0]) for v in evb.values()]
    allone += [(t, ct[t[2]], name) for t in one]
    if one: print(f"{name}: n={len(one)} cost={sum(t[0] for t in one)/len(one):.3f} hit={sum(t[1] for t in one)/len(one):.3f} EV={ev(one):+.4f}")
bym = collections.defaultdict(list)
for t, m, _ in allone: bym[m].append(t)
for m in sorted(bym):
    v = bym[m]; print(f"  {m}: n={len(v)} cost={sum(t[0] for t in v)/len(v):.3f} hit={sum(t[1] for t in v)/len(v):.3f} EV={ev(v):+.4f}")
one = [t for t, _, _ in allone]
print(f"ALL: n={len(one)} EV={ev(one):+.4f} CI95={boot({t[2]: [t] for t in one}, ev, B=2000)}")
