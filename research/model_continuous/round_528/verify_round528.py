"""Independent verification of round 528 result.json using scipy.optimize
(not the Newton solvers in score_round528.py), an independent rebuild of the
prior-timed on-ice shot-attempt share factor, look-ledger checks and
real-Kalshi counts.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln, expit

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research' / 'model_continuous'))
import look_ledger  # noqa: E402

FACTOR_COL = 'oi_cf_share'
FACTOR_CENTER = 0.5
FACTOR_SCALE = 0.10
WINDOW_GAMES = 20
MIN_PRIOR_GAMES = 5
MIN_PRIOR_ATTEMPTS = 50.0
SHARE_PSEUDO = 100.0
FOLDS = [('2024-25', ['2023-24']), ('2025-26', ['2023-24', '2024-25']),
         ('2026-27', ['2023-24', '2024-25', '2025-26'])]

r = json.load(open(OUT / 'result.json'))
con = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nhl_contracts_features.parquet')
dat_raw = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nhl_dataset.parquet')
checks = []


def chk(name, ok, detail=''):
    checks.append(dict(name=name, ok=bool(ok), detail=str(detail)))
    print(('PASS' if ok else 'FAIL'), name, detail)


# --- independent rebuild of oi_cf_share (rolling strictly-prior within player) ---
d = dat_raw.sort_values(['pid', 'start_dt', 'gid']).reset_index(drop=True)
g = d.groupby('pid', sort=False)
cf = g['on_cf'].transform(lambda s: s.shift(1).rolling(WINDOW_GAMES, min_periods=1).sum())
ca = g['on_ca'].transform(lambda s: s.shift(1).rolling(WINDOW_GAMES, min_periods=1).sum())
nv = g['on_cf'].transform(lambda s: s.shift(1).rolling(WINDOW_GAMES, min_periods=1).count())
nr = d['gid'].notna().astype(float).groupby(d['pid'], sort=False).transform(
    lambda s: s.shift(1).rolling(WINDOW_GAMES, min_periods=1).count())
share = (cf + 0.5 * SHARE_PSEUDO) / (cf + ca + SHARE_PSEUDO)
d[FACTOR_COL] = share.where((nv >= MIN_PRIOR_GAMES) & (nv == nr) &
                            ((cf + ca) >= MIN_PRIOR_ATTEMPTS), np.nan)
chk('box usable rows', int(d[FACTOR_COL].notna().sum()) == r['data_meta']['box_usable_rows_by_stat']['points'],
    int(d[FACTOR_COL].notna().sum()))
chk('box no duplicates', d.duplicated(['gid', 'pid']).sum() == 0, d.duplicated(['gid', 'pid']).sum())

# direct PRIOR spot check: recompute factor from strictly earlier start_dt rows for 25 sampled rows
sample = d[d[FACTOR_COL].notna()].sample(25, random_state=20261232)
ok_prior = True
bad = []
for row in sample.itertuples():
    prev = d[(d['pid'] == row.pid) & (d['start_dt'] < row.start_dt)]
    prev = prev.sort_values(['start_dt', 'gid']).tail(WINDOW_GAMES)
    if len(prev) < MIN_PRIOR_GAMES or prev[['on_cf', 'on_ca']].isna().any().any():
        ok_prior = False
        bad.append((row.gid, row.pid, 'elig_mismatch'))
        continue
    s_cf = float(prev['on_cf'].sum())
    s_ca = float(prev['on_ca'].sum())
    if s_cf + s_ca < MIN_PRIOR_ATTEMPTS:
        ok_prior = False
        bad.append((row.gid, row.pid, 'att_mismatch'))
        continue
    v = (s_cf + 0.5 * SHARE_PSEUDO) / (s_cf + s_ca + SHARE_PSEUDO)
    if abs(v - row.oi_cf_share) > 1e-12:
        ok_prior = False
        bad.append((row.gid, row.pid, float(v), float(row.oi_cf_share)))
chk('oi_cf_share strictly PRIOR (25 sampled rows)', ok_prior, bad[:3])

# deterministic invariance: current-row on_cf/on_ca/outcome cannot change own factor
elig_idx = d[d[FACTOR_COL].notna()].index
idx = int(elig_idx[100])
before = float(d.loc[idx, FACTOR_COL])
d2 = d.copy()
d2.loc[idx, 'on_cf'] = 999.0
d2.loc[idx, 'on_ca'] = 0.0
d2.loc[idx, 'y_points'] = 99.0
g2 = d2.groupby('pid', sort=False)
cf2 = g2['on_cf'].transform(lambda s: s.shift(1).rolling(WINDOW_GAMES, min_periods=1).sum())
ca2 = g2['on_ca'].transform(lambda s: s.shift(1).rolling(WINDOW_GAMES, min_periods=1).sum())
nv2 = g2['on_cf'].transform(lambda s: s.shift(1).rolling(WINDOW_GAMES, min_periods=1).count())
nr2 = d2['gid'].notna().astype(float).groupby(d2['pid'], sort=False).transform(
    lambda s: s.shift(1).rolling(WINDOW_GAMES, min_periods=1).count())
sh2 = (cf2 + 0.5 * SHARE_PSEUDO) / (cf2 + ca2 + SHARE_PSEUDO)
f2 = sh2.where((nv2 >= MIN_PRIOR_GAMES) & (nv2 == nr2) & ((cf2 + ca2) >= MIN_PRIOR_ATTEMPTS), np.nan)
after = float(f2.loc[idx])
chk('current-row inputs/outcome do not enter own factor', abs(after - before) < 1e-15,
    f'{before} vs {after}')

merged = con.merge(d[['gid', 'pid', 'oi_cf_share']], on=['gid', 'pid'], how='left')
u = merged[merged['stat'] == 'points'].dropna(subset=['y', 'market_p', FACTOR_COL]).copy()
chk('contracts points usable rows', len(u) == r['data_meta']['contracts_points_usable_rows'], len(u))
chk('contracts points usable games', u['gid'].nunique() == r['data_meta']['contracts_points_usable_games'],
    u['gid'].nunique())
u['m'] = np.log(np.clip(u.market_p, 1e-4, 1 - 1e-4) / (1 - np.clip(u.market_p, 1e-4, 1 - 1e-4)))
u['oc1'] = (u[FACTOR_COL].astype(float) - FACTOR_CENTER) / FACTOR_SCALE
u['y_f'] = u['y'].astype(float)
all_rows = []
for test_season, train_seasons in FOLDS:
    tr = u[u.season.isin(train_seasons)]
    te = u[u.season == test_season].copy()
    for name, cols in [('base', ['m']), ('chal', ['m', 'oc1'])]:
        X = np.column_stack([np.ones(len(tr))] + [tr[c].to_numpy() for c in cols])
        ytr = tr.y_f.to_numpy()
        fun = lambda b: np.mean(np.logaddexp(0, X @ b) - ytr * (X @ b))
        res = minimize(fun, np.zeros(X.shape[1]), method='BFGS', options={'gtol': 1e-8, 'maxiter': 2000})
        Xte = np.column_stack([np.ones(len(te))] + [te[c].to_numpy() for c in cols])
        te['p_' + name] = expit(Xte @ res.x)
        if name == 'chal':
            te['chal_coef_oc1'] = res.x[2]
    te['diff'] = (te.p_chal - te.y_f) ** 2 - (te.p_base - te.y_f) ** 2
    all_rows.append(te)
    fr = next(f for f in r['contracts_points']['folds'] if f['test_season'] == test_season)
    chk(f'contract fold {test_season} n', len(te) == fr['n_rows'], len(te))
    chk(f'contract fold {test_season} games', te.gid.nunique() == fr['n_games'], te.gid.nunique())
    chk(f'contract fold {test_season} delta_brier', abs(te['diff'].mean() - fr['delta_brier']) < 1e-8,
        f"{te['diff'].mean():.10g} vs {fr['delta_brier']:.10g}")
    chk(f'contract fold {test_season} coef_oc1',
        abs(te['chal_coef_oc1'].iloc[0] - fr['coef_oc1']) < 1e-6,
        f"{te['chal_coef_oc1'].iloc[0]:.8f} vs {fr['coef_oc1']:.8f}")
Ap = pd.concat(all_rows, ignore_index=True)
dp = float(((Ap.p_chal - Ap.y_f) ** 2 - (Ap.p_base - Ap.y_f) ** 2).mean())
pool = r['contracts_points']['pooled']
chk('contract pooled n', len(Ap) == pool['n_rows'], len(Ap))
chk('contract pooled games', Ap.gid.nunique() == pool['n_games'], Ap.gid.nunique())
chk('contract pooled delta_brier', abs(dp - pool['delta_brier']) < 1e-8,
    f'{dp:.10g} vs {pool["delta_brier"]:.10g}')
chk('contract pooled brier baseline', abs(((Ap.p_base - Ap.y_f) ** 2).mean() - pool['brier_baseline']) < 1e-8)
chk('contract pooled brier challenger', abs(((Ap.p_chal - Ap.y_f) ** 2).mean() - pool['brier_challenger']) < 1e-8)
chk('contract pooled brier raw market',
    abs(((Ap.market_p - Ap.y_f) ** 2).mean() - pool['brier_raw_market']) < 1e-8)
chk('contract pooled CI contains effect', pool['delta_brier_ci'][0] < dp < pool['delta_brier_ci'][1],
    pool['delta_brier_ci'])

for stat, key in [('points', 'box_points'), ('sog', 'box_sog')]:
    ycol = f'y_{stat}'
    rate_col = 'point_rate60_prior' if stat == 'points' else 'sog_rate60_prior'
    db = d.dropna(subset=[FACTOR_COL, 'toi_prior', rate_col, ycol]).copy()
    db['oc1'] = (db[FACTOR_COL].astype(float) - FACTOR_CENTER) / FACTOR_SCALE
    db['mu0'] = np.maximum(db[rate_col] * db['toi_prior'] / 60.0, 1e-6)
    db['y_f'] = db[ycol].astype(float)
    rows = []
    for test_season, train_seasons in FOLDS:
        tr = db[db.season.isin(train_seasons)]
        te = db[db.season == test_season].copy()
        ytr = tr.y_f.to_numpy()
        otr = np.log(tr.mu0.to_numpy())
        Xtr_b = np.ones((len(tr), 1))
        Xtr_c = np.column_stack([np.ones(len(tr)), tr.oc1.to_numpy()])
        Xte_b = np.ones((len(te), 1))
        Xte_c = np.column_stack([np.ones(len(te)), te.oc1.to_numpy()])
        ote = np.log(te.mu0.to_numpy())

        def nll(b, X, y, off):
            mu = np.exp(np.clip(X @ b + off, -20, 10))
            return float(np.mean(mu - y * np.log(np.maximum(mu, 1e-12))))
        rb = minimize(nll, np.zeros(1), args=(Xtr_b, ytr, otr), method='BFGS', options={'gtol': 1e-8})
        rc = minimize(nll, np.zeros(2), args=(Xtr_c, ytr, otr), method='BFGS', options={'gtol': 1e-8})
        mub = np.exp(np.clip(Xte_b @ rb.x + ote, -20, 10))
        muc = np.exp(np.clip(Xte_c @ rc.x + ote, -20, 10))
        yte = te.y_f.to_numpy()
        llb = yte * np.log(np.maximum(mub, 1e-12)) - mub - gammaln(yte + 1)
        llc = yte * np.log(np.maximum(muc, 1e-12)) - muc - gammaln(yte + 1)
        te['diff'] = llc - llb
        te['coef'] = rc.x[1]
        rows.append(te)
        fr = next(f for f in r[key]['folds'] if f['test_season'] == test_season)
        chk(f'{key} fold {test_season} n', len(te) == fr['n_rows'], len(te))
        chk(f'{key} fold {test_season} delta_loglik',
            abs(te['diff'].mean() - fr['delta_loglik_per_row']) < 1e-7,
            f"{te['diff'].mean():.10g} vs {fr['delta_loglik_per_row']:.10g}")
        chk(f'{key} fold {test_season} coef', abs(rc.x[1] - fr['coef_oc1']) < 1e-6,
            f'{rc.x[1]:.8f} vs {fr["coef_oc1"]:.8f}')
    Bp = pd.concat(rows, ignore_index=True)
    dmean = float(Bp['diff'].mean())
    chk(f'{key} pooled n', len(Bp) == r[key]['pooled']['n_rows'], len(Bp))
    chk(f'{key} pooled games', Bp.gid.nunique() == r[key]['pooled']['n_games'], Bp.gid.nunique())
    chk(f'{key} pooled delta_loglik', abs(dmean - r[key]['pooled']['delta_loglik_per_row']) < 1e-7,
        f'{dmean:.10g} vs {r[key]["pooled"]["delta_loglik_per_row"]:.10g}')
    chk(f'{key} pooled CI contains effect', r[key]['pooled']['ci'][0] < dmean < r[key]['pooled']['ci'][1],
        r[key]['pooled']['ci'])

rows = [x for x in look_ledger._read() if x['sample_id'] == r['sample_id'] and x['round'] == '528']
chk('look ledger rows', len(rows) == 3, len(rows))
chk('look ledger variants',
    {x['variant'] for x in rows} == {'contracts_points_dBrier_vs_cal_market',
                                     'box_points_dLL_per_row', 'box_sog_dLL_per_row'},
    sorted(x['variant'] for x in rows))

# Real-Kalshi / holdout count checks: only 3 Dec 25 PT ticker-sides from one game
settled = set()
max_date = ''
months = {'JAN': '01', 'FEB': '02', 'MAR': '03', 'APR': '04', 'MAY': '05', 'JUN': '06', 'JUL': '07',
          'AUG': '08', 'SEP': '09', 'OCT': '10', 'NOV': '11', 'DEC': '12'}
settled_by_day = {}
post23 = set()
for line in open(ROOT / 'research' / 'forward_tracker' / 'results.jsonl'):
    line = line.strip()
    if not line:
        continue
    try:
        o = json.loads(line)
    except Exception:
        continue
    if o.get('result') in ('yes', 'no') and o.get('ticker'):
        settled.add(o['ticker'])
        m = re.search(r'-26([A-Z]{3})(\d{2})', o['ticker'])
        if m and m.group(1) in months:
            dd = f"2026-{months[m.group(1)]}-{m.group(2)}"
            if dd > max_date:
                max_date = dd
            settled_by_day.setdefault(dd, set()).add(o['ticker'])
            if dd > '2026-12-23':
                post23.add(o['ticker'])
chk('unique settled tickers >= 30400', len(settled) >= 30400, len(settled))
chk('post-Dec-23 settled tickers are only 3 Dec 25 SAS@NYK sides',
    len(post23) == 3 and all('26DEC25SASNYK' in t for t in post23),
    f'{len(post23)} ticker(s); max_date={max_date}')
chk('Dec 23 settled tickers present', len(settled_by_day.get('2026-12-23', set())) > 1500,
    len(settled_by_day.get('2026-12-23', set())))

summary = dict(passed=all(c['ok'] for c in checks), n_checks=len(checks), checks=checks,
               unique_settled_tickers=len(settled), max_settled_ticker_date=max_date,
               post_dec23_settled_tickers=len(post23))
json.dump(summary, open(OUT / 'verification.json', 'w'), indent=2)
print('ALL PASS' if summary['passed'] else 'FAILURES PRESENT',
      f'({sum(c["ok"] for c in checks)}/{len(checks)})')
if not summary['passed']:
    raise SystemExit(1)
