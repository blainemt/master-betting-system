"""Exp 216: chronological OOS test of scout-2026-12-08-223 (CBB halves mean-revert; spread-bucket mean shift for cushion legs).
PRE-REGISTERED RULE (written before running; paper/offline, read-only on data/cbb/*.parquet):
 Data: games.parquet finals with both halves; spread = median home_spread across books in closing_lines.parquet (explicit_close).
 Train = seasons 2024-2026. Test = season 2027 (2026-27 to date) ONLY. Caveat: the scout already printed a 2027 slope, so the
 test season is not blind for T1; T2's train-fitted shifts are new.
 T1 (slope): OLS slope of 2H residual on 1H residual (resid = half margin - expected/2), regulation-only games, test season.
   Game-level bootstrap B=2000, 90% CI. KILL if point > -0.10. PASS if point <= -0.10 and CI upper < 0.
 T2 (bucket shift for '-10 cushion' = favourite residual > -10): fit on train: sd of full residual and mean favourite residual
   per |spread| bucket [0,5),[5,10),[10,inf). On test, |spread|>=10: gap = empirical hit - Normal(0, sd_train) prob.
   KILL if gap < 1pp at n>=1500; if n<1500, verdict INSUFFICIENT_N (report CI). Also paired-bootstrap log-loss difference,
   all buckets, cushion k in {6,8,10,12}: model B Normal(shift_bucket, sd_train) vs model A Normal(0, sd_train). B must beat A
   (diff CI90 upper < 0) to count as an improvement. Run regulation-only (primary) and OT-inclusive (full final margin; robustness,
   scout kill rule: kill if effect vanishes with OT).
 m: 3 confirmatory cells (T1, T2 reg, T2 OT). Not a market-edge test: no Kalshi asks are used.
"""
import json, numpy as np, pandas as pd
from math import erf, sqrt
rng = np.random.default_rng(216)
B = 2000
cl = pd.read_parquet('../../data/cbb/closing_lines.parquet'); cl = cl[cl.home_spread.notna()]
sp = cl.groupby('game_id', as_index=False).home_spread.median()
g0 = pd.read_parquet('../../data/cbb/games.parquet')
g0 = g0[(g0.final == True) & g0.home_score.notna() & g0.away_score.notna()].merge(sp, on='game_id')
g0['exp'] = -g0.home_spread; g0['m'] = g0.home_score - g0.away_score; g0['r'] = g0.m - g0.exp
g0['fav_res'] = np.where(g0.exp >= 0, g0.r, -g0.r); g0['spabs'] = g0.exp.abs()
g0['bucket'] = pd.cut(g0.spabs, [-0.01, 5, 10, 1e9], right=False, labels=['0-5', '5-10', '10+']).astype(str)
Phi = np.vectorize(lambda z: 0.5 * (1 + erf(z / sqrt(2))))
out = {'exp': 216, 'hypothesis': 'scout-2026-12-08-223'}
reg = g0[(g0.periods == 2) & g0.home_h1.notna() & g0.away_h1.notna()].copy()
reg['e1'] = (reg.home_h1 - reg.away_h1) - reg.exp / 2; reg['e2'] = (reg.m - (reg.home_h1 - reg.away_h1)) - reg.exp / 2
def slope(x, y): return float(np.polyfit(x, y, 1)[0])
tr = reg[reg.season.between(2024, 2026)]; te = reg[reg.season == 2027]
bs = [slope(te.e1.values[i], te.e2.values[i]) for i in (rng.integers(0, len(te), len(te)) for _ in range(B))]
t1 = {'train_slope': slope(tr.e1, tr.e2), 'n_train': len(tr), 'test_slope': slope(te.e1, te.e2), 'n_test': len(te),
      'ci90': [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))]}
t1['verdict'] = 'KILL' if t1['test_slope'] > -0.10 else ('PASS' if t1['ci90'][1] < 0 else 'NO_CI')
out['T1'] = t1
def t2(d, label):
    tr = d[d.season.between(2024, 2026)]; te = d[d.season == 2027].copy()
    sd = float(tr.r.std()); shifts = tr.groupby('bucket').fav_res.mean().to_dict()
    big = te[te.bucket == '10+']; hit = (big.fav_res > -10).values.astype(float)
    pN = float(Phi(10 / sd)); gaps = [hit[rng.integers(0, len(hit), len(hit))].mean() - pN for _ in range(B)]
    res = {'sd_train': sd, 'shifts_train': {k: float(v) for k, v in shifts.items()}, 'n_train': len(tr), 'n_test': len(te),
           'big_n': len(big), 'big_hit': float(hit.mean()), 'normal_p': pN, 'gap_pp': 100 * (hit.mean() - pN),
           'gap_ci90_pp': [100 * float(np.percentile(gaps, 5)), 100 * float(np.percentile(gaps, 95))],
           'train_big_hit': float((tr[tr.bucket == '10+'].fav_res > -10).mean())}
    mu = te.bucket.map(shifts).values.astype(float); L = []
    for k in (6, 8, 10, 12):
        y = (te.fav_res.values > -k).astype(float)
        pa = np.clip(Phi(k / sd), 1e-6, 1 - 1e-6) * np.ones(len(te)); pb = np.clip(Phi((k + mu) / sd), 1e-6, 1 - 1e-6)
        L.append(-(y * np.log(pb) + (1 - y) * np.log(1 - pb)) + (y * np.log(pa) + (1 - y) * np.log(1 - pa)))
    D = np.mean(L, axis=0)  # per-game mean over k of (LL_B - LL_A); negative = B better
    bd = [D[rng.integers(0, len(D), len(D))].mean() for _ in range(B)]
    res['logloss_B_minus_A'] = float(D.mean()); res['ll_ci90'] = [float(np.percentile(bd, 5)), float(np.percentile(bd, 95))]
    by = {}
    for b, x in te.groupby('bucket'):
        by[b] = {'n': len(x), 'hit10': float((x.fav_res > -10).mean()), 'normal0': pN,
                 'normal_shift': float(Phi((10 + shifts[b]) / sd)), 'mean_fav_res': float(x.fav_res.mean())}
    res['test_by_bucket'] = by
    if res['big_n'] >= 1500: res['verdict_gap'] = 'KILL' if res['gap_pp'] < 1 else 'PASS'
    else: res['verdict_gap'] = 'INSUFFICIENT_N'
    res['verdict_ll'] = 'IMPROVES' if res['ll_ci90'][1] < 0 else ('WORSE' if res['ll_ci90'][0] > 0 else 'NO_DIFF')
    out['T2_' + label] = res
t2(reg, 'regulation'); t2(g0[g0.periods >= 2], 'ot_inclusive')
json.dump(out, open('exp216_scout223_results.json', 'w'), indent=1)
print(json.dumps(out, indent=1))
