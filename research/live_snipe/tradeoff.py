"""Best achievable $10 payout at joint hit chance >= T on tonight's live scans (replay, graded).
python3 research/live_snipe/tradeoff.py -> research/live_snipe/tradeoff_2026-10-21.json
p used for the joint constraint: v2 (props 50/50 est+mid blend, totals = mid, margins v1 w/ Q4 blowout -> mid), and separately mid.
Price = product of asks x 1.10 markup (median of tonight's quotes) + Kalshi fee 0.07*q*(1-q) per contract.
Legs: ask 0.05-0.95, bid>0, <= 1 per player, <= 2 per game, starters only for props.
"""
import json, os, sys, math, collections
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, ROOT)
from research.model_v2 import live_eval as L, live_v2 as V
MARKUP = 1.10
rows, F = L.load()
for r in rows:
    if r['kind2'] == 'prop': r['v2'] = V.prop_v2(r['est'], r['mid'])
    elif r['sub'] == 'total': r['v2'] = r['mid']
    else: r['v2'] = r['mid'] if (r['rem_game'] <= 12 and abs(r['cur']) >= 20) else r['est']
by_scan = collections.defaultdict(list)
for r in rows: by_scan[r['scan_pt'][:15]].append(r)  # 10-minute buckets
def best(cands, key, T):
    c = [r for r in cands if 0.05 <= r['ask'] <= 0.95 and (r['kind2'] == 'game_line' or r.get('starter', True)) and r[key] > 0]
    c.sort(key=lambda r: math.log(r['ask'])/math.log(r[key]) if r[key] < 1 else 0, reverse=True)  # most payout per unit of probability spent
    sel = []; jp = 1; pa = 1; players = set(); games = collections.Counter()
    for r in c:
        if r.get('player') and r['player'] in players: continue
        if games[r['game']] >= 2: continue
        if jp*r[key] < T: continue
        sel.append(r); jp *= r[key]; pa *= r['ask']; games[r['game']] += 1
        if r.get('player'): players.add(r['player'])
    if not sel: return None
    q = min(0.99, pa*MARKUP); cost = q+0.07*q*(1-q)
    return dict(n=len(sel), joint_p=round(jp, 3), mkt_joint=round(math.prod(r['mid'] for r in sel), 3), price=round(q, 4), payout_on_10=round(10/cost, 2), hit=int(all(r['y'] for r in sel)), legs=[(r['who'], r['strike'], r['ask'], round(r[key], 3), r['y']) for r in sel])
out = {}
for key in ('v2', 'mid'):
    for T in (0.5, 0.33, 0.2, 0.1):
        res = [b for s in sorted(by_scan) if (b := best(by_scan[s], key, T))]
        pays = sorted(b['payout_on_10'] for b in res)
        out[f'{key}>={T}'] = dict(n_snapshots=len(res), median_payout=pays[len(pays)//2] if pays else None, max_payout=pays[-1] if pays else None,
            mean_joint_p=round(sum(b['joint_p'] for b in res)/len(res), 3) if res else None, mean_mkt_joint=round(sum(b['mkt_joint'] for b in res)/len(res), 3) if res else None,
            realized_hit_rate=round(sum(b['hit'] for b in res)/len(res), 3) if res else None, example=res[len(res)//2] if res else None)
json.dump(out, open(os.path.join(ROOT, 'research/live_snipe/tradeoff_2026-10-21.json'), 'w'), indent=1)
for k, v in out.items(): print(k, {a: b for a, b in v.items() if a != 'example'})
