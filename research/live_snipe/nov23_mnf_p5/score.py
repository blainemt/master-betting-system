#!/usr/bin/env python3
"""P5 MNF scorer: NFL prop NO singles, NO ask 15-60c, model = nfl p0 pmf + cal_blend_v1 over|nfl Platt (same as nov22_nfl/score.py).
Usage: score.py PRED_JSON [markets_raw.json]  -> candidates.json"""
import sys, json, math, bisect
sys.dont_write_bytecode = True
sys.path.insert(0, '/workspace/master-betting')
from research.codex_nov5_spec_alts.score_spec import key
from research.codex_nov4_kalshi.score import calibrate
from research.codex_nov5_best_mix.sources import PROP
ROOT = '/workspace/master-betting'
FEE_K = 0.07
cal = json.load(open(ROOT + '/data/iteration/cal_blend_v1.json'))['platt']
pred = json.load(open(sys.argv[1]))
assert '.stale' not in sys.argv[1]
players = {key(p['display']): p for p in pred['players'].values()}
M = json.load(open(sys.argv[2] if len(sys.argv) > 2 else 'markets_raw.json'))
rows = []
for m in M:
    series = m['ticker'].split('-')[0]
    prop = PROP.get(series)
    if not prop or series == 'KXNFLPASSYDS':
        continue
    name = m['title'].split(':')[0].strip()
    pl = players.get(key(name))
    if not pl or prop not in pl['markets']:
        continue
    mm = pl['markets'][prop]
    if mm.get('unconfirmed'):
        continue  # same as nov22_nfl/score.py: unconfirmed (receptions) pmfs are not used
    line = m['floor_strike']
    if mm.get('pmf'):
        raw_over = max(0., min(1., 1 - sum(mm['pmf'][:math.floor(line) + 1])))
    elif mm.get('quantiles'):
        qs = mm['quantiles']; n = len(qs); i = bisect.bisect_right(qs, line)
        if i == 0: cdf = 0.5 / (n + 1)
        elif i >= n: cdf = 1 - 0.5 / (n + 1)
        else:
            lo, hi = qs[i-1], qs[i]; fr = (line - lo) / (hi - lo) if hi > lo else 0
            cdf = (i + fr) / (n + 1)
        raw_over = max(0., min(1., 1 - cdf))
    else:
        continue
    p_over = calibrate(raw_over, cal['over|nfl'])
    no_ask = float(m.get('no_ask_dollars') or 0)
    fee = math.ceil(FEE_K * no_ask * (1 - no_ask) * 100) / 100 if no_ask else 0
    rows.append(dict(ticker=m['ticker'], title=m['title'], player=name, team=pl['team'], market=prop, line=line,
                     model_mean=mm.get('mean'), raw_no=1 - raw_over, model_no=1 - p_over,
                     no_ask=no_ask, no_bid=float(m.get('no_bid_dollars') or 0), fee=fee, cost=no_ask + fee,
                     edge=(1 - p_over) - (no_ask + fee), gap=abs((1 - p_over) - no_ask),
                     yes_bid_size=float(m.get('yes_bid_size_fp') or 0), status=m['status'],
                     injury_file=pl.get('injury_status')))
band = [r for r in rows if 0.15 <= r['no_ask'] <= 0.60 and r['status'] == 'active']
band.sort(key=lambda r: -r['edge'])
json.dump(dict(all=rows, band=band), open('candidates.json', 'w'), indent=1)
print('scored', len(rows), 'in band', len(band))
for r in band[:15]:
    print(f"{r['title'][:42]:42} {r['team']} NOask {r['no_ask']:.2f} bid {r['no_bid']:.2f} fee {r['fee']:.2f} modelNO {r['model_no']:.3f} rawNO {r['raw_no']:.3f} edge {r['edge']:+.3f} gap {r['gap']:.3f} mean {r['model_mean']:.1f}")
