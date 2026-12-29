#!/usr/bin/env python3
"""Evaluate PREREG_HUNT_B_2026-11-14.md on games starting Nov 14-20 2026 PT. Run AFTER Nov 20 finals are settled.
Steps: python3 hunt_b_extract.py && python3 hunt_b_settle.py && python3 hunt_b_forward_eval.py   (read-only DB scan + public API)."""
import json, random, collections, statistics as st
from hunt_b_scan import kalshi_legs, dabble_legs
LO, HI = '2026-11-14', '2026-11-20'
def boot(L, B=4000, seed=14):
    g = collections.defaultdict(list)
    for l in L: g[l['game']].append(l['x'])
    G = list(g.values())
    if not G: return None
    rnd = random.Random(seed); bs = sorted(st.mean([x for gg in (rnd.choice(G) for _ in G) for x in gg]) for _ in range(B))
    return dict(n=sum(map(len, G)), games=len(G), effect=round(st.mean([x for gg in G for x in gg]), 4), lo=round(bs[100], 4), hi=round(bs[3899], 4))
K = [l for l in kalshi_legs() if LO <= l['date'] <= HI]; D = [l for l in dabble_legs() if LO <= l['date'] <= HI]
NBA4 = ('points', 'rebounds', 'assists', 'threes')
H = {
 'B1': ([l for l in K if l['sport'] == 'nba' and l['mtype'] in NBA4 and l['side'] == 'NO' and .85 <= l['ask'] < .95 and l['width'] != '>.06'], 30),
 'B2': ([l for l in K if l['sport'] == 'nba' and l['mtype'] in NBA4 + ('points_rebounds_assists',) and l['width'] == '>.06'], 30),
 'B3': ([l for l in D if l['sport'] == 'nba' and l['mtype'] == 'points_rebounds' and l['side'] == 'over'], 30),
 'B4': ([l for l in K if l['sport'] == 'nhl' and l['mtype'] == 'goals' and l['side'] == 'NO' and l['ask'] >= .95], 30),
}
out = {}
for k, (L, ming) in H.items():
    b = boot(L); out[k] = dict(b or {}, verdict='INSUFFICIENT' if not b or b['games'] < ming else 'PASS' if b['hi'] < 0 else 'FAIL')
print(json.dumps(out, indent=1)); json.dump(out, open('hunt_b_forward_result.json', 'w'), indent=1)
