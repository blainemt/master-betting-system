"""Round 527: full-season multi-season walk-forward test of team prior-7-day
cumulative travel load (travel7 = sum of travel_km over the team's strictly
prior team-games within the 7 calendar days before the target game; PRIOR
clock) on NHL skater points/SOG props (bookmaker-close proxy) and box-score
outcomes.

Read-only on research/freebuff_runs/*.parquet. Writes result.json under
round_527 only and registers 3 looks in LOOK_LEDGER.
Adapted from round 524 (score_round524.py); factor changed to travel7.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import gammaln

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research' / 'model_continuous'))
import look_ledger  # noqa: E402

SEED = 20261231
B = 2000
FACTOR_COL = 'travel7'
FACTOR_CENTER = 2000.0
FACTOR_SCALE = 1000.0  # tw1 = (travel7 - 2000.0) / 1000.0 => per +1000 km prior-7d travel
SAMPLE_ID = 'nhl_team_travel7_skater_fs_wf_2023_2026'


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def fit_logistic(X, y, max_iter=60, tol=1e-9):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    beta = np.zeros(X.shape[1])
    beta[0] = np.log(max(y.mean(), 1e-6) / max(1 - y.mean(), 1e-6))
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -20, 20)
        p = 1.0 / (1.0 + np.exp(-eta))
        w = np.maximum(p * (1 - p), 1e-9)
        g = X.T @ (y - p)
        H = X.T @ (X * w[:, None])
        step = np.linalg.solve(H + 1e-9 * np.eye(X.shape[1]), g)
        beta = beta + step
        if np.max(np.abs(step)) < tol:
            break
    return beta


def pred_logistic(beta, X):
    eta = np.clip(np.asarray(X, dtype=float) @ beta, -20, 20)
    return 1.0 / (1.0 + np.exp(-eta))


def fit_poisson_glm(X, y, offset, max_iter=80, tol=1e-9):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    off = np.asarray(offset, dtype=float)
    beta = np.zeros(X.shape[1])
    mu0 = np.exp(np.clip(off, -20, 10))
    beta[0] = np.log(max(y.sum(), 1e-6) / max(mu0.sum(), 1e-6))
    for _ in range(max_iter):
        eta = np.clip(X @ beta + off, -20, 10)
        mu = np.exp(eta)
        g = X.T @ (y - mu)
        H = X.T @ (X * mu[:, None])
        step = np.linalg.solve(H + 1e-9 * np.eye(X.shape[1]), g)
        beta = beta + step
        if np.max(np.abs(step)) < tol:
            break
    return beta


def poisson_loglik(y, mu):
    return y * np.log(np.maximum(mu, 1e-12)) - mu - gammaln(y + 1.0)


def cluster_boot_mean_diff(diff, gid, B=B, seed=SEED):
    df = pd.DataFrame({'d': np.asarray(diff, dtype=float), 'gid': np.asarray(gid)})
    g = df.groupby('gid', sort=False)['d'].agg(['sum', 'count'])
    sums = g['sum'].to_numpy()
    cnts = g['count'].to_numpy()
    G = len(cnts)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)
    est = float(sums.sum() / cnts.sum())
    sd = float(np.std(boot, ddof=1))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    from scipy import stats as _stats
    p_norm = float(2 * _stats.norm.sf(abs(est) / sd)) if sd > 0 else 1.0
    return dict(effect=est, ci=[float(lo), float(hi)], boot_sd=sd, p_norm=p_norm)


def add_travel7(dat):
    """Strictly-prior team travel7 built from the team's prior team-games."""
    t = dat.drop_duplicates(['gid', 'team'])[['gid', 'team', 'start_dt', 'travel_km']].copy()
    t['start_dt'] = pd.to_datetime(t['start_dt'])
    out = []
    for team, g in t.groupby('team', sort=False):
        g = g.sort_values('start_dt').reset_index(drop=True)
        st = g['start_dt'].values
        km = g['travel_km'].to_numpy(dtype=float)
        vals = []
        cnts = []
        for i in range(len(g)):
            lo = st[i] - np.timedelta64(7, 'D')
            m = (st >= lo) & (st < st[i])
            cnts.append(int(m.sum()))
            if m.sum() == 0 or np.isnan(km[m]).any():
                vals.append(np.nan)
            else:
                vals.append(float(km[m].sum()))
        g['travel7'] = vals
        g['n_prior7'] = cnts
        out.append(g)
    o = pd.concat(out, ignore_index=True)
    assert o.duplicated(['gid', 'team']).sum() == 0
    m = dat.merge(o[['gid', 'team', 'travel7', 'n_prior7']], on=['gid', 'team'], how='left')
    assert len(m) == len(dat)
    assert m.duplicated(['gid', 'pid']).sum() == 0
    return m


def contract_eval(con):
    con = con.dropna(subset=['y', 'market_p', FACTOR_COL]).copy()
    con['m'] = logit(con['market_p'].to_numpy())
    con['d_sog'] = (con['stat'] == 'sog').astype(float)
    con['tw1'] = (con[FACTOR_COL].astype(float) - FACTOR_CENTER) / FACTOR_SCALE
    con['y'] = con['y'].astype(float)
    folds = [('2024-25', ['2023-24']), ('2025-26', ['2023-24', '2024-25']),
             ('2026-27', ['2023-24', '2024-25', '2025-26'])]
    preds = []
    fold_rows = []
    for test_season, train_seasons in folds:
        tr = con[con['season'].isin(train_seasons)]
        te = con[con['season'] == test_season].copy()
        Xb_tr = np.column_stack([np.ones(len(tr)), tr['m'], tr['d_sog']])
        Xc_tr = np.column_stack([np.ones(len(tr)), tr['m'], tr['d_sog'], tr['tw1']])
        Xb_te = np.column_stack([np.ones(len(te)), te['m'], te['d_sog']])
        Xc_te = np.column_stack([np.ones(len(te)), te['m'], te['d_sog'], te['tw1']])
        ytr = tr['y'].to_numpy()
        bb = fit_logistic(Xb_tr, ytr)
        bc = fit_logistic(Xc_tr, ytr)
        pb = pred_logistic(bb, Xb_te)
        pc = pred_logistic(bc, Xc_te)
        yte = te['y'].to_numpy()
        mb = np.mean((pb - yte) ** 2)
        mc = np.mean((pc - yte) ** 2)
        mr = np.mean((te['market_p'].to_numpy() - yte) ** 2)
        d = (pc - yte) ** 2 - (pb - yte) ** 2
        fold_rows.append(dict(test_season=test_season, train_seasons=train_seasons,
                              n_rows=int(len(te)), n_games=int(te['gid'].nunique()),
                              n_dates=int(te['date'].nunique()),
                              y_mean=float(yte.mean()), market_p_mean=float(te['market_p'].mean()),
                              brier_raw_market=float(mr), brier_baseline=float(mb), brier_challenger=float(mc),
                              delta_brier=float(mc - mb), delta_brier_ci=cluster_boot_mean_diff(d, te['gid'].to_numpy())['ci'],
                              coef_tw1=float(bc[3]), baseline_coef_m=float(bb[1]), baseline_intercept=float(bb[0]),
                              challenger_coef_m=float(bc[1]), challenger_intercept=float(bc[0])))
        preds.append(pd.DataFrame({'gid': te['gid'].to_numpy(), 'season': test_season,
                                   'stat': te['stat'].to_numpy(), 'y': yte,
                                   'p_base': pb, 'p_chal': pc, 'market_p': te['market_p'].to_numpy(),
                                   'diff_brier': d}))
    P = pd.concat(preds, ignore_index=True)
    pooled = cluster_boot_mean_diff(P['diff_brier'].to_numpy(), P['gid'].to_numpy())
    by_stat = {}
    for stat, sub in P.groupby('stat'):
        by_stat[stat] = cluster_boot_mean_diff(sub['diff_brier'].to_numpy(), sub['gid'].to_numpy())
        by_stat[stat]['n_rows'] = int(len(sub))
        by_stat[stat]['n_games'] = int(sub['gid'].nunique())
    brier_base_pool = float(np.mean((P['p_base'] - P['y']) ** 2))
    brier_chal_pool = float(np.mean((P['p_chal'] - P['y']) ** 2))
    brier_raw_pool = float(np.mean((P['market_p'] - P['y']) ** 2))
    ll_base = float(-np.mean(P['y'] * np.log(np.clip(P['p_base'], 1e-9, 1)) + (1 - P['y']) * np.log(np.clip(1 - P['p_base'], 1e-9, 1))))
    ll_chal = float(-np.mean(P['y'] * np.log(np.clip(P['p_chal'], 1e-9, 1)) + (1 - P['y']) * np.log(np.clip(1 - P['p_chal'], 1e-9, 1))))
    return dict(n_rows=int(len(con)), n_games=int(con['gid'].nunique()),
                test_n_rows=int(len(P)), test_n_games=int(P['gid'].nunique()),
                folds=fold_rows, pooled=dict(n_rows=int(len(P)), n_games=int(P['gid'].nunique()),
                                             delta_brier=pooled['effect'], delta_brier_ci=pooled['ci'],
                                             boot_sd=pooled['boot_sd'], p_norm=pooled['p_norm'],
                                             brier_raw_market=brier_raw_pool,
                                             brier_baseline=brier_base_pool,
                                             brier_challenger=brier_chal_pool,
                                             delta_logloss=float(ll_chal - ll_base)),
                by_stat=by_stat)


def box_eval(d, stat):
    ycol = f'y_{stat}'
    rate_col = 'point_rate60_prior' if stat == 'points' else 'sog_rate60_prior'
    db = d.dropna(subset=[FACTOR_COL, 'toi_prior', rate_col, ycol]).copy()
    db['tw1'] = (db[FACTOR_COL].astype(float) - FACTOR_CENTER) / FACTOR_SCALE
    db['mu0'] = np.maximum(db[rate_col].astype(float) * db['toi_prior'].astype(float) / 60.0, 1e-6)
    db['offset'] = np.log(db['mu0'])
    db['y'] = db[ycol].astype(float)
    folds = [('2024-25', ['2023-24']), ('2025-26', ['2023-24', '2024-25']),
             ('2026-27', ['2023-24', '2024-25', '2025-26'])]
    fold_rows = []
    preds = []
    for test_season, train_seasons in folds:
        tr = db[db['season'].isin(train_seasons)]
        te = db[db['season'] == test_season]
        Xb_tr = np.ones((len(tr), 1))
        Xc_tr = np.column_stack([np.ones(len(tr)), tr['tw1'].to_numpy()])
        Xb_te = np.ones((len(te), 1))
        Xc_te = np.column_stack([np.ones(len(te)), te['tw1'].to_numpy()])
        ytr = tr['y'].to_numpy()
        otr = tr['offset'].to_numpy()
        ote = te['offset'].to_numpy()
        bb = fit_poisson_glm(Xb_tr, ytr, otr)
        bc = fit_poisson_glm(Xc_tr, ytr, otr)
        mub = np.exp(np.clip(Xb_te @ bb + ote, -20, 10))
        muc = np.exp(np.clip(Xc_te @ bc + ote, -20, 10))
        yte = te['y'].to_numpy()
        llb = poisson_loglik(yte, mub)
        llc = poisson_loglik(yte, muc)
        diff = llc - llb
        ci = cluster_boot_mean_diff(diff, te['gid'].to_numpy())
        fold_rows.append(dict(test_season=test_season, train_seasons=train_seasons,
                              n_rows=int(len(te)), n_games=int(te['gid'].nunique()),
                              y_mean=float(yte.mean()), mu0_mean=float(te['mu0'].mean()),
                              loglik_baseline=float(llb.mean()), loglik_challenger=float(llc.mean()),
                              delta_loglik_per_row=float(diff.mean()), ci=ci['ci'],
                              coef_tw1=float(bc[1]), irr_tw1=float(np.exp(bc[1])),
                              intercept=float(bc[0])))
        preds.append(pd.DataFrame({'gid': te['gid'].to_numpy(), 'season': test_season, 'y': yte,
                                   'll_base': llb, 'll_chall': llc, 'diff': diff}))
    P = pd.concat(preds, ignore_index=True)
    pooled = cluster_boot_mean_diff(P['diff'].to_numpy(), P['gid'].to_numpy())
    return dict(stat=stat, n_rows=int(len(db)), n_games=int(db['gid'].nunique()),
                test_n_rows=int(len(P)), test_n_games=int(P['gid'].nunique()),
                folds=fold_rows,
                pooled=dict(n_rows=int(len(P)), n_games=int(P['gid'].nunique()),
                            delta_loglik_per_row=pooled['effect'], ci=pooled['ci'],
                            boot_sd=pooled['boot_sd'], p_norm=pooled['p_norm']))


def holm(ps):
    m = len(ps)
    order = np.argsort(ps)
    adj = np.empty(m)
    prev = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * ps[idx])
        val = max(val, prev)
        adj[idx] = val
        prev = val
    return adj


def main():
    cap = look_ledger.check_planned_looks({SAMPLE_ID: 3})
    print('look capacity:', json.dumps(cap), flush=True)
    con = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nhl_contracts_features.parquet')
    dat_raw = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nhl_dataset.parquet')
    dat = add_travel7(dat_raw)
    con = con.merge(dat[['gid', 'pid', 'travel7', 'n_prior7']], on=['gid', 'pid'], how='left')
    con_res = contract_eval(con)
    print('contracts done', flush=True)
    pts = box_eval(dat, 'points')
    print('box points done', flush=True)
    sog = box_eval(dat, 'sog')
    print('box sog done', flush=True)
    result = dict(
        round=527, generated_utc=pd.Timestamp.utcnow().isoformat(),
        factor='NHL team prior-7-day cumulative travel load ((travel7 - 2000) / 1000, per +1000 km)',
        sample_id=SAMPLE_ID, seed=SEED, bootstrap_draws=B,
        factor_constants=dict(center=FACTOR_CENTER, scale=FACTOR_SCALE,
                              window_days=7, min_prior_team_games=1),
        data_meta=dict(
            contracts_total_rows=int(len(con)),
            contracts_usable_rows=con_res['n_rows'], contracts_usable_games=con_res['n_games'],
            contracts_test_rows=con_res['test_n_rows'], contracts_test_games=con_res['test_n_games'],
            box_usable_rows_by_stat=dict(points=pts['n_rows'], sog=sog['n_rows']),
            box_test_rows_by_stat=dict(points=pts['test_n_rows'], sog=sog['test_n_rows']),
            box_test_games_by_stat=dict(points=pts['test_n_games'], sog=sog['test_n_games']),
        ),
        contracts=con_res, box_points=pts, box_sog=sog,
    )
    pvals = [con_res['pooled']['p_norm'], pts['pooled']['p_norm'], sog['pooled']['p_norm']]
    adj = holm(pvals)
    looks = [
        (SAMPLE_ID, '527', 'contracts_dBrier_vs_cal_market', con_res['pooled']['delta_brier'],
         con_res['pooled']['delta_brier_ci'], con_res['test_n_rows'], con_res['pooled']['boot_sd']),
        (SAMPLE_ID, '527', 'box_points_dLL_per_row', pts['pooled']['delta_loglik_per_row'],
         pts['pooled']['ci'], pts['test_n_rows'], pts['pooled']['boot_sd']),
        (SAMPLE_ID, '527', 'box_sog_dLL_per_row', sog['pooled']['delta_loglik_per_row'],
         sog['pooled']['ci'], sog['test_n_rows'], sog['pooled']['boot_sd']),
    ]
    look_rows = []
    for (sid, rnd, var, eff, ci, n, sd) in looks:
        if not (ci[0] < eff < ci[1]):
            ci = [eff - 1.96 * sd, eff + 1.96 * sd]
        row = look_ledger.register_look(sid, rnd, var, eff, tuple(ci), n)
        look_rows.append(row)
    result['looks_registered'] = look_rows
    result['multiplicity'] = dict(
        raw_p_norm=dict(contracts_dBrier=pvals[0], box_points_dLL=pvals[1], box_sog_dLL=pvals[2]),
        holm_p=dict(contracts_dBrier=float(adj[0]), box_points_dLL=float(adj[1]), box_sog_dLL=float(adj[2])),
        family_size=3,
    )
    with open(OUT / 'result.json', 'w') as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result['multiplicity'], indent=2))
    print('CONTRACTS POOLED', json.dumps(result['contracts']['pooled'], indent=2))
    print('BOX POINTS POOLED', json.dumps(result['box_points']['pooled'], indent=2))
    print('BOX SOG POOLED', json.dumps(result['box_sog']['pooled'], indent=2))


if __name__ == '__main__':
    main()
