"""Loader for exp43_cache (read-only): all-band NBA/NHL prop sides at the S-2h hourly candle (same rule as Exp 43), both sides, settlement value y (scalar legs at value)."""
import os, json, sys, pandas as pd, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'exp43_cache')
SERIES = {'nba': ['KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNBAPRA', 'KXNBASTL', 'KXNBABLK'], 'nhl': ['KXNHLPTS', 'KXNHLAST', 'KXNHLGOAL', 'KXNHLSAVE']}
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
def build():
    sn = json.load(open(os.path.join(C, 'snapshots.json')))['snaps']; mk = {}
    for lg, ss in SERIES.items():
        for s in ss:
            for m in json.load(open(os.path.join(C, f'mk_{s}.json'))): mk[m['ticker']] = (lg, s, m)
    rows = []
    for t, v in sn.items():
        if t not in mk: continue
        lg, s, m = mk[t]; c = v['c']
        if not (v['T'] - 3600 <= c['ts'] <= v['T']) or c['bid'] is None or c['ask'] is None: continue
        bid, ask = float(c['bid']), float(c['ask'])
        if not (0 < bid <= ask < 1): continue
        res = m.get('result'); sv = float(m['settlement_value_dollars']) if m.get('settlement_value_dollars') is not None else None
        yv = 1.0 if res == 'yes' else 0.0 if res == 'no' else sv
        if yv is None: continue
        seg = m['event_ticker'].split('-')[1]; day = f"20{seg[:2]}-{MON[seg[2:5]]:02d}-{seg[5:7]}"
        player = t.split('-')[2] if t.count('-') >= 2 else ''
        for side, a, y in (('yes', ask, yv), ('no', round(1 - bid, 4), 1 - yv)):
            rows.append(dict(lg=lg, series=s, ticker=t, side=side, a=a, spread=ask - bid, y=y, binary=res in ('yes', 'no'), day=day, gm=lg + ':' + seg, player=player, mk=t.rsplit('-', 1)[0] if False else '-'.join(t.split('-')[:3])))
    D = pd.DataFrame(rows)
    return D
def load():
    p = '/tmp/lpe2_sides.parquet'
    if os.path.exists(p): return pd.read_parquet(p)
    D = build(); D.to_parquet(p); return D
if __name__ == '__main__':
    D = load(); print(D.shape, D.day.min(), D.day.max(), D.gm.nunique()); print(D[(D.day <= '2026-11-27')].shape, D[D.day <= '2026-11-27'].gm.nunique(), D[D.day <= '2026-11-27'].day.nunique())
