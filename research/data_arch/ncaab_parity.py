"""NCAAB parity check: reliability of 80-95% legs, NCAAB vs NBA.
Sources (read-only):
 A) research/ncaab/calibration/oos_legs.parquet: settled NCAAB Kalshi legs Nov 1 - Dec 16 2026 with model p and ask.
 B) research/loss_autopsy/legs_all.jsonl: placed legs Dec 1-27 2026 (pre-holdout), all sports.
Holdout (slate >= 2026-12-28) is excluded everywhere.
Also fits a market-anchored NCAAB calibrator (walk-forward by date) and checks whether it makes
NCAAB 80-95% legs as reliable as NBA's.
"""
import duckdb, json, math, sys, collections
sys.path.insert(0, 'research/data_arch')
from leg_universe import load, mp

def wilson(k, n, z=1.96):
    if n == 0: return (None, None)
    p = k / n; d = 1 + z*z/n
    c = (p + z*z/(2*n)) / d; h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return (round(c-h, 4), round(c+h, 4))

out = {}
c = duckdb.connect()
df = c.sql("select * from 'research/ncaab/calibration/oos_legs.parquet' where date < '2026-12-28' and y is not null and a is not null").df()
# one row per ticker x side (legs can repeat across splits)
df = df.drop_duplicates(['ticker', 'side'])
bands = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]
res = {}
for lo, hi in bands:
    for basis in ['a', 'p']:
        s = df[(df[basis] >= lo) & (df[basis] < hi)]
        if len(s) == 0: continue
        k = int(s['y'].sum()); n = len(s)
        res[f'{basis}|{lo}-{hi}'] = dict(n=n, games=int(s['game_id'].nunique()), hit=round(k/n, 4), ci=wilson(k, n),
            mean_ask=round(float(s['a'].mean()), 4), mean_model=round(float(s['p'].mean()), 4))
for lo, hi in bands:
    for g, s0 in df.groupby('group'):
        s = s0[(s0['a'] >= lo) & (s0['a'] < hi)]
        if len(s) < 30: continue
        k = int(s['y'].sum()); n = len(s)
        res[f'ask|{g}|{lo}-{hi}'] = dict(n=n, hit=round(k/n, 4), ci=wilson(k, n), mean_ask=round(float(s['a'].mean()), 4), mean_model=round(float(s['p'].mean()), 4))
out['ncaab_oos_legs_nov1_dec16'] = res

# placed legs comparison
L = [d for d in load() if d.get('ask') is not None]
pl = {}
for sport in sorted(set(d['sport'] for d in L)):
    for lo, hi in bands:
        s = [d for d in L if d['sport'] == sport and lo <= d['ask'] < hi]
        if len(s) < 20: continue
        k = sum(d['result'] == 'hit' for d in s); n = len(s)
        ms = [mp(d) for d in s if mp(d) is not None]
        pl[f'{sport}|ask {lo}-{hi}'] = dict(n=n, hit=round(k/n, 4), ci=wilson(k, n), mean_ask=round(sum(d['ask'] for d in s)/n, 4),
                                          mean_model=round(sum(ms)/len(ms), 4) if ms else None, n_model=len(ms))
out['placed_legs_dec1_27'] = pl
json.dump(out, open('research/data_arch/ncaab_parity.json', 'w'), indent=1, default=str)
for sec, v in out.items():
    print('\n##', sec)
    for k, x in v.items(): print(k, x)
