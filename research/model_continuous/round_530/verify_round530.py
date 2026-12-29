"""Independent verification of round 530 result.json using scipy.optimize
(not the Newton solvers in score_round530.py), an independent rebuild of the
prior-timed venue-specific SOG rate divergence factor, look-ledger checks and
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

FACTOR_COL = 'venue_sog_dev'
FACTOR_CENTER = 0.0
FACTOR_SCALE = 0.50
WINDOW_GAMES = 20
MIN_PRIOR_GAMES = 5
MIN_PRIOR_TOI = 60.0
MIN_VENUE_GAMES = 2
MIN_VENUE_TOI = 30.0
VENUE_PSEUDO_TOI = 240.0
FOLDS = [('2024-25', ['2023-24']), ('2025-26', ['2023-24', '2024-25']),
         ('2026-27', ['2023-24', '2024-25', '2025-26'])]

r = json.load(open(OUT / 'result.json'))
con = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nhl_contracts_features.parquet')
dat_raw = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nhl_dataset.parquet')
checks = []


def chk(name, ok, detail=''):
    checks.append(dict(name=name, ok=bool(ok), detail=str(detail)))
    print(('PASS' if ok else 'FAIL'), name, detail)


# --- independent rebuild of venue_sog_dev (rolling strictly-prior within player) ---
d = dat_raw.sort_values(['pid', 'start_dt', 'gid']).reset_index(drop=True)
g = d.groupby('pid', sort=False)


def roll(s):
    return s.shift(1).rolling(WINDOW_GAMES, min_periods=1)


sog_s = g['y_sog'].transform(lambda s: roll(s).sum())
toi_s = g['cur_toi'].transform(lambda s: roll(s).sum())
nv = g['y_sog'].transform(lambda s: roll(s).count())
nr = d['gid'].notna().astype(float).groupby(d['pid'], sort=False).transform(lambda s: roll(s).count())
home = (d['home'] == 1).astype(float)
# venue-restricted prior sums using explicit masked columns
sog_h = g['y_sog'].transform(lambda s: roll(s).sum())  # placeholder replaced below


def masked_venue_sum(val_col, mask_series):
    tmp = d.assign(_v=val_col * mask_series, _m=mask_series)
    tg = tmp.groupby('pid', sort=False)
    return (tg['_v'].transform(lambda s: roll(s).sum()),
            tg['_m'].transform(lambda s: roll(s).sum()))


sog_h_s, n_h = masked_venue_sum(d['y_sog'].astype(float).to_numpy(), home.to_numpy())
toi_h_s, _ = masked_venue_sum(d['cur_toi'].astype(float).to_numpy(), home.to_numpy())
sog_a_s, n_a = masked_venue_sum(d['y_sog'].astype(float).to_numpy(), (1.0 - home).to_numpy())
toi_a_s, _ = masked_venue_sum(d['cur_toi'].astype(float).to_numpy(), (1.0 - home).to_numpy())
vsog = pd.Series(np.where(home == 1, sog_h_s, sog_a_s))
vtoi = pd.Series(np.where(home == 1, toi_h_s, toi_a_s))
vn = pd.Series(np.where(home == 1, n_h, n_a))
r_all = 60.0 * sog_s / toi_s
dev = (60.0 * vsog - r_all * vtoi) / (vtoi + VENUE_PSEUDO_TOI)
elig = ((nv >= MIN_PRIOR_GAMES) & (nv == nr) & (toi_s >= MIN_PRIOR_TOI) &
        (vn >= MIN_VENUE_GAMES) & (vtoi >= MIN_VENUE_TOI))
d[FACTOR_COL] = dev.where(elig, np.nan)
chk('box eligible rows', int(d[FACTOR_COL].notna().sum()) == r['data_meta']['box_usable_rows_by_stat']['sog'],
    int(d[FACTOR_COL].notna().sum()))
chk('box eligible games', d.loc[d[FACTOR_COL].notna(), 'gid'].nunique() == 4406,
    d.loc[d[FACTOR_COL].notna(), 'gid'].nunique())
chk('box no duplicates', d.duplicated(['gid', 'pid']).sum() == 0, d.duplicated(['gid', 'pid']).sum())

# direct PRIOR spot check: recompute factor from strictly earlier start_dt rows for 25 sampled rows
sample = d[d[FACTOR_COL].notna()].sample(25, random_state=20261234)
ok_prior = True
bad = []
for row in sample.itertuples():
    prev = d[(d['pid'] == row.pid) & (d['start_dt'] < row.start_dt)]
    prev = prev.sort_values(['start_dt', 'gid']).tail(WINDOW_GAMES)
    if len(prev) < MIN_PRIOR_GAMES or prev['y_sog'].isna().any():
        ok_prior = False
        bad.append((row.gid, row.pid, 'elig_mismatch'))
        continue
    s_toi = float(prev['cur_toi'].sum())
    s_sog = float(prev['y_sog'].sum())
    if s_toi < MIN_PRIOR_TOI:
        ok_prior = False
        bad.append((row.gid, row.pid, 'toi_threshold_mismatch'))
        continue
    vp = prev[prev['home'] == row.home]
    if len(vp) < MIN_VENUE_GAMES or float(vp['cur_toi'].sum()) < MIN_VENUE_TOI:
        ok_prior = False
        bad.append((row.gid, row.pid, 'venue_threshold_mismatch'))
        continue
    r_all_v = 60.0 * s_sog / s_toi
    v_toi = float(vp['cur_toi'].sum())
    v_sog = float(vp['y_sog'].sum())
    v = (60.0 * v_sog - r_all_v * v_toi) / (v_toi + VENUE_PSEUDO_TOI)
    if abs(v - row.venue_sog_dev) > 1e-12:
        ok_prior = False
        bad.append((row.gid, row.pid, float(v), float(row.venue_sog_dev)))
chk('venue_sog_dev strictly PRIOR (25 sampled rows)', ok_prior, bad[:3])

# deterministic invariance: current-row y_sog/cur_toi/outcome cannot change own factor
elig_idx = d[d[FACTOR_COL].notna()].index
idx = int(elig_idx[100])
before = float(d.loc[idx, FACTOR_COL])
d2 = d.copy()
d2.loc[idx, 'y_sog'] = 99.0
d2.loc[idx, 'cur_toi'] = 99.0
g2 = d2.groupby('pid', sort=False)
s2 = g2['y_sog'].transform(lambda s: roll(s).sum())
t2 = g2['cur_toi'].transform(lambda s: roll(s).sum())
nv2 = g2['y_sog'].transform(lambda s: roll(s).count())
nr2 = d2['gid'].notna().astype(float).groupby(d2['pid'], sort=False).transform(lambda s: roll(s).count())
hm2 = (d2['home'] == 1).astype(float)


def mv2(val_col, mask_series):
    tmp = d2.assign(_v=val_col * mask_series, _m=mask_series)
    tg = tmp.groupby('pid', sort=False)
    return (tg['_v'].transform(lambda s: roll(s).sum()),
            tg['_m'].transform(lambda s: roll(s).sum()))


sh2, nh2 = mv2(d2['y_sog'].astype(float).to_numpy(), hm2.to_numpy())
th2, _ = mv2(d2['cur_toi'].astype(float).to_numpy(), hm2.to_numpy())
sa2, na2 = mv2(d2['y_sog'].astype(float).to_numpy(), (1.0 - hm2).to_numpy())
ta2, _ = mv2(d2['cur_toi'].astype(float).to_numpy(), (1.0 - hm2).to_numpy())
vs2 = pd.Series(np.where(hm2 == 1, sh2, sa2))
vt2 = pd.Series(np.where(hm2 == 1, th2, ta2))
vn2 = pd.Series(np.where(hm2 == 1, nh2, na2))
ra2 = 60.0 * s2 / t2
dv2 = (60.0 * vs2 - ra2 * vt2) / (vt2 + VENUE_PSEUDO_TOI)
el2 = ((nv2 >= MIN_PRIOR_GAMES) & (nv2 == nr2) & (t2 >= MIN_PRIOR_TOI) &
       (vn2 >= MIN_VENUE_GAMES) & (vt2 >= MIN_VENUE_TOI))
f2 = dv2.where(el2, np.nan)
after = float(f2.loc[idx])
chk('current-row inputs/outcome do not enter own factor', abs(after - before) < 1e-15,
    f'{before} vs {after}')

merged = con.merge(d[['gid', 'pid', 'venue_sog_dev']], on=['gid', 'pid'], how='left')
for stat, key in [('sog', 'contracts_sog'), ('points', 'contracts_points_descriptive')]:
    u = merged[merged['stat'] == stat].dropna(subset=['y', 'market_p', FACTOR_COL]).copy()
    chk(f'contracts {stat} usable rows', len(u) == r['data_meta'][f'contracts_{stat}_usable_rows'], len(u))
    chk(f'contracts {stat} usable games', u['gid'].nunique() == r['data_meta'][f'contracts_{stat}_usable_games'],
        u['gid'].nunique())
    u['m'] = np.log(np.clip(u.market_p, 1e-4, 1 - 1e-4) / (1 - np.clip(u.market_p, 1e-4, 1 - 1e-4)))
    u['vd1'] = (u[FACTOR_COL].astype(float) - FACTOR_CENTER) / FACTOR_SCALE
    u['y_f'] = u['y'].astype(float)
    all_rows = []
    for test_season, train_seasons in FOLDS:
        tr = u[u.season.isin(train_seasons)]
        te = u[u.season == test_season].copy()
        for name, cols in [('base', ['m']), ('chal', ['m', 'vd1'])]:
            X = np.column_stack([np.ones(len(tr))] + [tr[c].to_numpy() for c in cols])
            ytr = tr.y_f.to_numpy()
            fun = lambda b: np.mean(np.logaddexp(0, X @ b) - ytr * (X @ b))
            res = minimize(fun, np.zeros(X.shape[1]), method='BFGS', options={'gtol': 1e-8, 'maxiter': 2000})
            Xte = np.column_stack([np.ones(len(te))] + [te[c].to_numpy() for c in cols])
            te['p_' + name] = expit(Xte @ res.x)
            if name == 'chal':
                te['chal_coef_vd1'] = res.x[2]
        te['diff'] = (te.p_chal - te.y_f) ** 2 - (te.p_base - te.y_f) ** 2
        all_rows.append(te)
        fr = next(f for f in r[key]['folds'] if f['test_season'] == test_season)
        chk(f'contract {stat} fold {test_season} n', len(te) == fr['n_rows'], len(te))
        chk(f'contract {stat} fold {test_season} games', te.gid.nunique() == fr['n_games'], te.gid.nunique())
        chk(f'contract {stat} fold {test_season} delta_brier', abs(te['diff'].mean() - fr['delta_brier']) < 1e-8,
            f"{te['diff'].mean():.10g} vs {fr['delta_brier']:.10g}")
        chk(f'contract {stat} fold {test_season} coef_vd1',
            abs(te['chal_coef_vd1'].iloc[0] - fr['coef_vd1']) < 1e-6,
            f"{te['chal_coef_vd1'].iloc[0]:.8f} vs {fr['coef_vd1']:.8f}")
    Ap = pd.concat(all_rows, ignore_index=True)
    dp = float(((Ap.p_chal - Ap.y_f) ** 2 - (Ap.p_base - Ap.y_f) ** 2).mean())
    pool = r[key]['pooled']
    chk(f'contract {stat} pooled n', len(Ap) == pool['n_rows'], len(Ap))
    chk(f'contract {stat} pooled games', Ap.gid.nunique() == pool['n_games'], Ap.gid.nunique())
    chk(f'contract {stat} pooled delta_brier', abs(dp - pool['delta_brier']) < 1e-8,
        f'{dp:.10g} vs {pool["delta_brier"]:.10g}')
    chk(f'contract {stat} pooled brier baseline', abs(((Ap.p_base - Ap.y_f) ** 2).mean() - pool['brier_baseline']) < 1e-8)
    chk(f'contract {stat} pooled brier challenger', abs(((Ap.p_chal - Ap.y_f) ** 2).mean() - pool['brier_challenger']) < 1e-8)
    chk(f'contract {stat} pooled brier raw market',
        abs(((Ap.market_p - Ap.y_f) ** 2).mean() - pool['brier_raw_market']) < 1e-8)
    chk(f'contract {stat} pooled CI contains effect', pool['delta_brier_ci'][0] < dp < pool['delta_brier_ci'][1],
        pool['delta_brier_ci'])

for stat, key in [('sog', 'box_sog'), ('points', 'box_points')]:
    ycol = f'y_{stat}'
    rate_col = 'point_rate60_prior' if stat == 'points' else 'sog_rate60_prior'
    db = d.dropna(subset=[FACTOR_COL, 'toi_prior', rate_col, ycol]).copy()
    db['vd1'] = (db[FACTOR_COL].astype(float) - FACTOR_CENTER) / FACTOR_SCALE
    db['mu0'] = np.maximum(db[rate_col] * db['toi_prior'] / 60.0, 1e-6)
    db['y_f'] = db[ycol].astype(float)
    rows = []
    for test_season, train_seasons in FOLDS:
        tr = db[db.season.isin(train_seasons)]
        te = db[db.season == test_season].copy()
        ytr = tr.y_f.to_numpy()
        otr = np.log(tr.mu0.to_numpy())
        Xtr_b = np.ones((len(tr), 1))
        Xtr_c = np.column_stack([np.ones(len(tr)), tr.vd1.to_numpy()])
        Xte_b = np.ones((len(te), 1))
        Xte_c = np.column_stack([np.ones(len(te)), te.vd1.to_numpy()])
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
        chk(f'{key} fold {test_season} coef', abs(rc.x[1] - fr['coef_vd1']) < 1e-6,
            f'{rc.x[1]:.8f} vs {fr["coef_vd1"]:.8f}')
    Bp = pd.concat(rows, ignore_index=True)
    dmean = float(Bp['diff'].mean())
    chk(f'{key} pooled n', len(Bp) == r[key]['pooled']['n_rows'], len(Bp))
    chk(f'{key} pooled games', Bp.gid.nunique() == r[key]['pooled']['n_games'], Bp.gid.nunique())
    chk(f'{key} pooled delta_loglik', abs(dmean - r[key]['pooled']['delta_loglik_per_row']) < 1e-7,
        f'{dmean:.10g} vs {r[key]["pooled"]["delta_loglik_per_row"]:.10g}')
    chk(f'{key} pooled CI contains effect', r[key]['pooled']['ci'][0] < dmean < r[key]['pooled']['ci'][1],
        r[key]['pooled']['ci'])

rows = [x for x in look_ledger._read() if x['sample_id'] == r['sample_id'] and x['round'] == '530']
chk('look ledger rows', len(rows) == 3, len(rows))
chk('look ledger variants',
    {x['variant'] for x in rows} == {'contracts_sog_dBrier_vs_cal_market',
                                     'box_sog_dLL_per_row', 'box_points_dLL_per_row'},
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
