#!/usr/bin/env python3
"""(a) Market calibration of every Kalshi prop slice: league x stat x side x price band.
Data: last pregame Kalshi ladder quote per ticker (<=6h before start) from snapshots.db, settled via Kalshi public
results (prebuilt read-only in research/grok_work/edge_hunt_2026-11-22/legs_*.json). Taker price = side's ask; fee 0.07*P*(1-P).
Metric per contract: pnl = hit - ask - fee. ROI = sum pnl / sum (ask+fee). SE clustered by game.
Preregistered decision rule (written before looking at slice results, 2026-11-22 23:50 PT):
  family = all discovery slices (start < 2026-11-13) with n>=100 and games>=8; BH q=0.10 two-sided on mean pnl.
  SURVIVOR  = BH-pass in discovery AND confirmation (start >= 2026-11-13) same sign with 95% CI excluding 0.
  LEAD      = (BH-pass, confirmation same sign but CI includes 0) OR (disc nominal p<0.05 and conf same sign p<0.10).
  Same rule for negative slices -> 'AVOID'.
"""
import json, collections, sys
from common import *

def load(lg):
    d = json.load(open(LEGS % lg)); out = []
    by = collections.defaultdict(dict)
    for x in d: by[x['ticker']][x['side']] = x
    for tk, s in by.items():
        for side, x in s.items():
            if x['mins_before'] > 360 or not (0.01 <= x['ask'] < 1): continue
            o = s.get('NO' if side == 'YES' else 'YES')
            mid = None
            if o and 0 < o['ask'] < 1 and x['ask'] + o['ask'] - 1 <= 0.10: mid = (x['ask'] + 1 - o['ask']) / 2
            out.append(dict(lg=lg, game=game_of(x['event']), ticker=tk, mk=x['market'].replace('PROP:player_', ''),
                            prop=x['market'].startswith('PROP'), side=side, ask=x['ask'], hit=x['hit'], mid=mid,
                            start=x['start'][:10], band=band(x['ask']), mins=x['mins_before'], player=x.get('player'), line=x.get('line')))
    return out

pnl = lambda r: r['hit'] - r['ask'] - FEE(r['ask'])
cost = lambda r: r['ask'] + FEE(r['ask'])

def main():
    rows = [r for lg in ('nfl', 'nba', 'nhl') for r in load(lg)]
    slices = collections.defaultdict(list)
    for r in rows:
        stats = [r['mk']] + (['ALLPROPS'] if r['prop'] else [])
        for st in stats:
            for b in (r['band'], 'ALL'):
                if b: slices[(r['lg'], st, r['side'], b)].append(r)
        # scoring-event / low-count rungs, both sides (Blaine 11:43 PM): anytime goal/point, 0-1-2 threes, etc.
        if r['prop'] and r['line'] is not None and r['line'] <= 3.5 and r['mk'] in ('goals', 'points', 'threes', 'assists', 'rebounds') :
            if not (r['lg'] == 'nba' and r['mk'] in ('points',)):
                slices[(r['lg'], r['mk'], r['side'], 'line%.1f' % r['line'])].append(r)
    res = []
    for k, rs in slices.items():
        d = [r for r in rs if r['start'] < SPLIT]; c = [r for r in rs if r['start'] >= SPLIT]
        S = {nm: cluster_stats(x, pnl, cost) for nm, x in (('all', rs), ('disc', d), ('conf', c))}
        mids = [r for r in rs if r['mid'] is not None]
        calib = cluster_stats(mids, lambda r: r['hit'] - r['mid']) if len(mids) >= 50 else None
        mk = cluster_stats(mids, lambda r: r['hit'] - r['mid'] - FEE(r['mid']), lambda r: r['mid'] + FEE(r['mid'])) if len(mids) >= 50 else None
        res.append(dict(key=k, S=S, calib=calib, maker_mid=mk, avg_ask=sum(r['ask'] for r in rs) / len(rs), hit=sum(r['hit'] for r in rs) / len(rs)))
    fam = [x for x in res if x['S']['disc'] and x['S']['disc']['n'] >= 100 and x['S']['disc']['games'] >= 8]
    rej = bh([x['S']['disc']['p'] for x in fam], 0.10)
    for x, rj in zip(fam, rej):
        D, C = x['S']['disc'], x['S']['conf']; x['bh'] = rj
        same = C is not None and C['n'] >= 30 and (C['mean'] > 0) == (D['mean'] > 0)
        sig = same and (C['lo'] > 0 or C['hi'] < 0)
        if rj and sig: v = 'SURVIVOR' if D['mean'] > 0 else 'AVOID(confirmed)'
        elif (rj and same) or (D['p'] < 0.05 and same and C['p'] < 0.10): v = 'LEAD' if D['mean'] > 0 else 'AVOID(lead)'
        else: v = 'null'
        x['verdict'] = v
    json.dump([dict(key=list(x['key']), verdict=x.get('verdict', 'too_small'), bh=x.get('bh'), avg_ask=x['avg_ask'], hit=x['hit'],
                    S=x['S'], calib=x['calib'], maker_mid=x['maker_mid']) for x in res], open(os.path.join(HERE, 'kalshi_scan.json'), 'w'), indent=0, default=float)
    print('family size', len(fam), 'BH rejections', sum(rej))
    f = lambda s: '—' if not s else f"n={s['n']} g={s['games']} ROI {100*s['roi']:+.1f}% [{100*s['roi_lo']:+.1f},{100*s['roi_hi']:+.1f}] p={s['p']:.3f}"
    for x in sorted(fam, key=lambda x: x['S']['disc']['p']):
        if x['verdict'] != 'null' or x['S']['disc']['p'] < 0.05:
            print(x['verdict'], x['key'], 'ask%.2f hit%.3f' % (x['avg_ask'], x['hit']), '| DISC', f(x['S']['disc']), '| CONF', f(x['S']['conf']), '| ALL', f(x['S']['all']))
if __name__ == "__main__": main()
