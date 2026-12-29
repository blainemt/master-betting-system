"""Exp 207b: post-hoc family rule R1 OOS check (ADDENDUM_2). Paper only, read-only."""
import sys, json, collections, datetime
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1]))
src = open(HERE / 'exp207_filters.py').read().split('# ---------------- T')[0]
ns = {'__file__': str(HERE / 'exp207_filters.py'), '__name__': 'exp207_lib'}; exec(compile(src, 'exp207_lib', 'exec'), ns)
T, stat, perday, pick, holm_bh, tipday = ns['T'], ns['stat'], ns['perday'], ns['pick'], ns['holm_bh'], ns['tipday']
B, SEED, RSEED = ns['B'], ns['SEED'], ns['RSEED']
rep, G, nl = T.build('report_2026-12-08.json'); assert len(G) == 7280
base = [r for r in G if not r['seed'] and r.get('cal_p') is not None and r['cal_p'] >= .80 and r.get('spread') is not None]
for r in base: r['day'] = tipday(r); r['cap'] = min(r['cal_p'], r['ask']); r['fee_'] = r.get('fee') or 0.0
def R1(r): return r['sport'] == 'nba' and ((r['market'] in ('player_points', 'player_rebounds', 'player_assists') and r['side'] == 'yes') or (r['market'] == 'player_rebounds' and r['side'] == 'no'))
Bf = lambda r: not r.get('gap8'); D90 = lambda r: r['cap'] >= .90; D95 = lambda r: r['cap'] >= .95
V = {'R1_keep': lambda r: not R1(r), 'R1_keep+B': lambda r: not R1(r) and Bf(r), 'R1_keep+D90': lambda r: not R1(r) and D90(r), 'R1_keep+B+D90': lambda r: not R1(r) and Bf(r) and D90(r), 'R1_keep+D95': lambda r: not R1(r) and D95(r), 'R1_DROPPED_group': R1, 'base_ref': lambda r: True}
SL = {'OOS_Dec5_7': lambda d: '2026-12-05' <= d <= '2026-12-07', 'INSAMPLE_ref_Dec3_4': lambda d: '2026-12-03' <= d <= '2026-12-04'}
res = dict(spec='exp207_ADDENDUM_2.md', run_at=datetime.datetime.now().isoformat(timespec='seconds'), B=B, seed=SEED); out = {}
for nm, f in V.items():
    one = pick([r for r in base if f(r)], lambda r: (r['sport'], r['game_id'], r['market'], str(r.get('player')), str(r.get('team')), r['side']), RSEED); o = {}
    for sn, sf in SL.items():
        s = [r for r in one if sf(r['day'])]
        if len(s) < 10: o[sn] = dict(n_legs=len(s)); continue
        st = stat(np.array([r['gkey'] for r in s]), np.array([r['ask'] for r in s]), np.array([r['fee_'] for r in s]), np.array([r['y'] for r in s], float), np.random.default_rng(SEED)); ds = sorted({r['day'] for r in s})
        st['IDEA56'] = dict(n_legs=len(s), n_games=st['n_games'], n_days=len(ds), date_min=ds[0], date_max=ds[-1]); st['legs_per_day'] = perday([r['day'] for r in s]); st['flags'] = 'TOO SHORT (n_days<14)' + ('; ' + st['flags'] if st['flags'] else '') + ('; CANNOT BUILD A 40-LEG TICKET' if st['legs_per_day']['median'] < 40 else ''); o[sn] = st
    out[nm] = o
res['variants'] = out
res['multiple_testing_OOS'] = holm_bh({k: out[k]['OOS_Dec5_7']['p_u_le_0'] for k in V if k not in ('R1_DROPPED_group', 'base_ref') and 'p_u_le_0' in out[k]['OOS_Dec5_7']})
json.dump(res, open(HERE / 'exp207b_family_rule_results.json', 'w'), indent=1, default=str)
for nm, o in out.items():
    for sn, s in o.items():
        if 'hit' in s: print(f"{nm:18s} {sn:20s} n{s['n_legs']:5d} g{s['n_games']:3d} hit {s['hit']:.4f} {s['hit_CI95']} px {s['mean_price_plus_fee']:.4f} u {s['u_pp']:+.2f} {s['u_CI95_pp']} p{s['p_u_le_0']} t40 {s['ticket40_hit']:.4f} t50 {s['ticket50_hit']:.4f} t60 {s['ticket60_hit']:.4f} lpd med {s['legs_per_day']['median']} min {s['legs_per_day']['min']} days {s['IDEA56']['n_days']}")
print(res['multiple_testing_OOS'])
