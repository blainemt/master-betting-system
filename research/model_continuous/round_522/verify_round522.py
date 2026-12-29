"""Independent verification of round 522 result.json using scipy.optimize (not the
Newton solvers in score_round522.py), plus look-ledger and count checks."""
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

FACTOR_COL = 'opp_pull_secs'
FACTOR_CENTER = 28.0
FACTOR_SCALE = 10.0
r = json.load(open(OUT / 'result.json'))
con = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nhl_contracts_features.parquet')
dat = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nhl_dataset.parquet')
checks = []


def chk(name, ok, detail=''):
    checks.append(dict(name=name, ok=bool(ok), detail=str(detail)))
    print(('PASS' if ok else 'FAIL'), name, detail)


u = con.dropna(subset=['y', 'market_p', FACTOR_COL]).copy()
chk('contract usable rows', len(u) == r['data_meta']['contracts_usable_rows'], len(u))
chk('contract usable games', u['gid'].nunique() == r['data_meta']['contracts_usable_games'], u['gid'].nunique())
P = u.pipe(lambda x: x.assign(m=np.log(np.clip(x.market_p, 1e-4, 1 - 1e-4) / (1 - np.clip(x.market_p, 1e-4, 1 - 1e-4))),
                              d_sog=(x['stat'] == 'sog').astype(float),
                              op1=(x[FACTOR_COL].astype(float) - FACTOR_CENTER) / FACTOR_SCALE,
                              y=x['y'].astype(float)))
folds = [('2024-25', ['2023-24']), ('2025-26', ['2023-24', '2024-25']),
         ('2026-27', ['2023-24', '2024-25', '2025-26'])]
all_rows = []
for test_season, train_seasons in folds:
    tr = P[P.season.isin(train_seasons)]
    te = P[P.season == test_season].copy()
    for name, cols in [('base', ['m', 'd_sog']), ('chal', ['m', 'd_sog', 'op1'])]:
        X = np.column_stack([np.ones(len(tr))] + [tr[c].to_numpy() for c in cols])
        ytr = tr.y.to_numpy()
        fun = lambda b: np.mean(np.logaddexp(0, X @ b) - ytr * (X @ b))
        res = minimize(fun, np.zeros(X.shape[1]), method='BFGS', options={'gtol': 1e-8, 'maxiter': 2000})
        Xte = np.column_stack([np.ones(len(te))] + [te[c].to_numpy() for c in cols])
        te['p_' + name] = expit(Xte @ res.x)
        if name == 'chal':
            te['chal_coef_op1'] = res.x[3]
    te['diff'] = (te.p_chal - te.y) ** 2 - (te.p_base - te.y) ** 2
    all_rows.append(te)
    fr = next(f for f in r['contracts']['folds'] if f['test_season'] == test_season)
    chk(f'contract fold {test_season} n', len(te) == fr['n_rows'], len(te))
    chk(f'contract fold {test_season} games', te.gid.nunique() == fr['n_games'], te.gid.nunique())
    chk(f'contract fold {test_season} delta_brier', abs(te['diff'].mean() - fr['delta_brier']) < 1e-8,
        f"{te['diff'].mean():.10g} vs {fr['delta_brier']:.10g}")
    chk(f'contract fold {test_season} coef_op1', abs(te['chal_coef_op1'].iloc[0] - fr['coef_op1']) < 1e-6,
        f"{te['chal_coef_op1'].iloc[0]:.8f} vs {fr['coef_op1']:.8f}")
Ap = pd.concat(all_rows, ignore_index=True)
dp = float(((Ap.p_chal - Ap.y) ** 2 - (Ap.p_base - Ap.y) ** 2).mean())
chk('contract pooled n', len(Ap) == r['contracts']['pooled']['n_rows'], len(Ap))
chk('contract pooled games', Ap.gid.nunique() == r['contracts']['pooled']['n_games'], Ap.gid.nunique())
chk('contract pooled delta_brier', abs(dp - r['contracts']['pooled']['delta_brier']) < 1e-8,
    f'{dp:.10g} vs {r["contracts"]["pooled"]["delta_brier"]:.10g}')
chk('contract pooled brier baseline', abs(((Ap.p_base - Ap.y) ** 2).mean() - r['contracts']['pooled']['brier_baseline']) < 1e-8, '')
chk('contract pooled brier challenger', abs(((Ap.p_chal - Ap.y) ** 2).mean() - r['contracts']['pooled']['brier_challenger']) < 1e-8, '')
chk('contract pooled brier raw market', abs(((Ap.market_p - Ap.y) ** 2).mean() - r['contracts']['pooled']['brier_raw_market']) < 1e-8, '')
chk('contract pooled CI contains effect',
    r['contracts']['pooled']['delta_brier_ci'][0] < dp < r['contracts']['pooled']['delta_brier_ci'][1], r['contracts']['pooled']['delta_brier_ci'])

for stat, key in [('points', 'box_points'), ('sog', 'box_sog')]:
    ycol = f'y_{stat}'
    rate_col = 'point_rate60_prior' if stat == 'points' else 'sog_rate60_prior'
    db = dat.dropna(subset=[FACTOR_COL, 'toi_prior', rate_col, ycol]).copy()
    db['op1'] = (db[FACTOR_COL].astype(float) - FACTOR_CENTER) / FACTOR_SCALE
    db['mu0'] = np.maximum(db[rate_col] * db['toi_prior'] / 60.0, 1e-6)
    db['y'] = db[ycol].astype(float)
    rows = []
    for test_season, train_seasons in folds:
        tr = db[db.season.isin(train_seasons)]
        te = db[db.season == test_season].copy()
        ytr = tr.y.to_numpy(); otr = np.log(tr.mu0.to_numpy())
        Xtr_b = np.ones((len(tr), 1)); Xtr_c = np.column_stack([np.ones(len(tr)), tr.op1.to_numpy()])
        Xte_b = np.ones((len(te), 1)); Xte_c = np.column_stack([np.ones(len(te)), te.op1.to_numpy()])
        ote = np.log(te.mu0.to_numpy())

        def nll(b, X, y, off):
            mu = np.exp(np.clip(X @ b + off, -20, 10))
            return float(np.mean(mu - y * np.log(np.maximum(mu, 1e-12))))
        rb = minimize(nll, np.zeros(1), args=(Xtr_b, ytr, otr), method='BFGS', options={'gtol': 1e-8})
        rc = minimize(nll, np.zeros(2), args=(Xtr_c, ytr, otr), method='BFGS', options={'gtol': 1e-8})
        mub = np.exp(np.clip(Xte_b @ rb.x + ote, -20, 10))
        muc = np.exp(np.clip(Xte_c @ rc.x + ote, -20, 10))
        yte = te.y.to_numpy()
        llb = yte * np.log(np.maximum(mub, 1e-12)) - mub - gammaln(yte + 1)
        llc = yte * np.log(np.maximum(muc, 1e-12)) - muc - gammaln(yte + 1)
        te['ll_base'] = llb; te['ll_chall'] = llc; te['diff'] = llc - llb
        te['coef'] = rc.x[1]
        rows.append(te)
        fr = next(f for f in r[key]['folds'] if f['test_season'] == test_season)
        chk(f'{key} fold {test_season} n', len(te) == fr['n_rows'], len(te))
        chk(f'{key} fold {test_season} delta_loglik', abs(te['diff'].mean() - fr['delta_loglik_per_row']) < 1e-7,
            f"{te['diff'].mean():.10g} vs {fr['delta_loglik_per_row']:.10g}")
        chk(f'{key} fold {test_season} coef', abs(rc.x[1] - fr['coef_op1']) < 1e-6, f'{rc.x[1]:.8f} vs {fr["coef_op1"]:.8f}')
    Bp = pd.concat(rows, ignore_index=True)
    d = float(Bp['diff'].mean())
    chk(f'{key} pooled n', len(Bp) == r[key]['pooled']['n_rows'], len(Bp))
    chk(f'{key} pooled games', Bp.gid.nunique() == r[key]['pooled']['n_games'], Bp.gid.nunique())
    chk(f'{key} pooled delta_loglik', abs(d - r[key]['pooled']['delta_loglik_per_row']) < 1e-7,
        f'{d:.10g} vs {r[key]["pooled"]["delta_loglik_per_row"]:.10g}')
    chk(f'{key} pooled CI contains effect', r[key]['pooled']['ci'][0] < d < r[key]['pooled']['ci'][1], r[key]['pooled']['ci'])

rows = [x for x in look_ledger._read() if x['sample_id'] == r['sample_id'] and x['round'] == '522']
chk('look ledger rows', len(rows) == 3, len(rows))
chk('look ledger variants', {x['variant'] for x in rows} == {'contracts_dBrier_vs_cal_market', 'box_points_dLL_per_row', 'box_sog_dLL_per_row'}, sorted(x['variant'] for x in rows))

# Real-Kalshi / holdout count checks: no new settled PT date beyond Dec 23 (round 521 scored Dec 23; Dec 24 has none)
settled = set()
max_date = ''
months = {'JAN': '01', 'FEB': '02', 'MAR': '03', 'APR': '04', 'MAY': '05', 'JUN': '06', 'JUL': '07',
          'AUG': '08', 'SEP': '09', 'OCT': '10', 'NOV': '11', 'DEC': '12'}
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
            d = f"2026-{months[m.group(1)]}-{m.group(2)}"
            if d > max_date:
                max_date = d
settled_by_day = {}
for line in open(ROOT / 'research' / 'forward_tracker' / 'results.jsonl'):
    line = line.strip()
    if not line:
        continue
    try:
        o = json.loads(line)
    except Exception:
        continue
    if o.get('result') in ('yes', 'no') and o.get('ticker'):
        m = re.search(r'-26([A-Z]{3})(\d{2})', o['ticker'])
        if m and m.group(1) in months:
            d = f"2026-{months[m.group(1)]}-{m.group(2)}"
            settled_by_day.setdefault(d, set()).add(o['ticker'])
chk('unique settled tickers >= 28300', len(settled) >= 28300, len(settled))
post23 = sum(len(v) for k, v in settled_by_day.items() if k > '2026-12-23')
chk('no new post-Dec-23 settled cohort (0 tickers)', post23 == 0, f'{post23} ticker(s); max_date={max_date}')
chk('Dec 23 settled tickers present', len(settled_by_day.get('2026-12-23', set())) > 1500, len(settled_by_day.get('2026-12-23', set())))

summary = dict(passed=all(c['ok'] for c in checks), n_checks=len(checks), checks=checks,
               unique_settled_tickers=len(settled), max_settled_ticker_date=max_date)
json.dump(summary, open(OUT / 'verification.json', 'w'), indent=2)
print('ALL PASS' if summary['passed'] else 'FAILURES PRESENT')
if not summary['passed']:
    raise SystemExit(1)
