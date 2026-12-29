"""Round 530: full-season multi-season walk-forward test of player prior
venue-specific SOG rate divergence (venue_sog_dev: prior up-to-20-game SOG/60
at the target venue minus the player's overall prior SOG/60, shrunk toward 0
with 240 pseudo-minutes; strictly PRIOR within player groups) on NHL skater
SOG/points props (bookmaker-close proxy) and box-score outcomes.

Read-only on research/freebuff_runs/*.parquet. Writes result.json under
round_530 only and registers 3 looks in LOOK_LEDGER.
Adapted from round 529 (score_round529.py); factor changed to venue_sog_dev.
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

SEED = 20261234
B = 2000
FACTOR_COL = 'venue_sog_dev'
FACTOR_CENTER = 0.0
FACTOR_SCALE = 0.50  # vd1 = venue_sog_dev / 0.5 => per +0.50 SOG/60 divergence
SAMPLE_ID = 'nhl_venue_split_sog_skater_fs_wf_2023_2026'
WINDOW_GAMES = 20
MIN_PRIOR_GAMES = 5
MIN_PRIOR_TOI = 60.0
MIN_VENUE_GAMES = 2
MIN_VENUE_TOI = 30.0
VENUE_PSEUDO_TOI = 240.0

FOLDS = [('2024-25', ['2023-24']), ('2025-26', ['2023-24', '2024-25']),
         ('2026-27', ['2023-24', '2024-25', '2025-26'])]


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
    return dict(effect=est, ci=[float(lo), float(hi)], boot_sd=sd, p_norm=p_norm,
                n_games=int(G))


def add_venue_sog_dev(dat):
    """Strictly-prior venue-specific SOG/60 divergence, built inside player groups."""
    d = dat.sort_values(['pid', 'start_dt', 'gid']).reset_index(drop=True)
    d['is_home'] = (d['home'] == 1).astype(float)
    for tag, mask in (('h', d['is_home']), ('a', 1.0 - d['is_home'])):
        d[f'sog_{tag}'] = d['y_sog'].astype(float) * mask
        d[f'toi_{tag}'] = d['cur_toi'].astype(float) * mask
        d[f'cnt_{tag}'] = mask
    g = d.groupby('pid', sort=False)

    def roll(s):
        return s.shift(1).rolling(WINDOW_GAMES, min_periods=1)

    sog_s = g['y_sog'].transform(lambda s: roll(s).sum())
    toi_s = g['cur_toi'].transform(lambda s: roll(s).sum())
    nval = g['y_sog'].transform(lambda s: roll(s).count())
    nrow = g['gid'].transform(lambda s: roll(s).count())
    vsog_h = g['sog_h'].transform(lambda s: roll(s).sum())
    vsog_a = g['sog_a'].transform(lambda s: roll(s).sum())
    vtoi_h = g['toi_h'].transform(lambda s: roll(s).sum())
    vtoi_a = g['toi_a'].transform(lambda s: roll(s).sum())
    nh = g['cnt_h'].transform(lambda s: roll(s).sum())
    na = g['cnt_a'].transform(lambda s: roll(s).sum())
    vsog = np.where(d['is_home'] == 1, vsog_h, vsog_a)
    vtoi = np.where(d['is_home'] == 1, vtoi_h, vtoi_a)
    vn = np.where(d['is_home'] == 1, nh, na)
    r_all = 60.0 * sog_s / toi_s
    dev = (60.0 * vsog - r_all * vtoi) / (vtoi + VENUE_PSEUDO_TOI)
    elig = ((nval >= MIN_PRIOR_GAMES) & (nval == nrow) & (toi_s >= MIN_PRIOR_TOI) &
            (vn >= MIN_VENUE_GAMES) & (vtoi >= MIN_VENUE_TOI))
    out = d.copy()
    out['n_prior_venue'] = vn
    out['prior_venue_toi_s'] = vtoi
    out['prior_venue_sog_s'] = vsog
    out['prior_toi_s'] = toi_s
    out[FACTOR_COL] = pd.Series(dev, index=d.index).where(elig, np.nan)
    assert len(out) == len(dat)
    assert out[['gid', 'pid']].duplicated().sum() == 0
    return out


def contract_eval(con, stat):
    d = con[con['stat'] == stat].dropna(subset=['y', 'market_p', FACTOR_COL]).copy()
    d['m'] = logit(d['market_p'].to_numpy())
    d['vd1'] = (d[FACTOR_COL].astype(float) - FACTOR_CENTER) / FACTOR_SCALE
    d['y'] = d['y'].astype(float)
    preds = []
    fold_rows = []
    for test_season, train_seasons in FOLDS:
        tr = d[d['season'].isin(train_seasons)]
        te = d[d['season'] == test_season].copy()
        # baseline = intercept + logit(market_p); challenger adds vd1
        Xb_tr = np.column_stack([np.ones(len(tr)), tr['m']])
        Xc_tr = np.column_stack([np.ones(len(tr)), tr['m'], tr['vd1']])
        Xb_te = np.column_stack([np.ones(len(te)), te['m']])
        Xc_te = np.column_stack([np.ones(len(te)), te['m'], te['vd1']])
        ytr = tr['y'].to_numpy()
        bb = fit_logistic(Xb_tr, ytr)
        bc = fit_logistic(Xc_tr, ytr)
        pb = pred_logistic(bb, Xb_te)
        pc = pred_logistic(bc, Xc_te)
        yte = te['y'].to_numpy()
        mb = np.mean((pb - yte) ** 2)
        mc = np.mean((pc - yte) ** 2)
        mr = np.mean((te['market_p'].to_numpy() - yte) ** 2)
        diff = (pc - yte) ** 2 - (pb - yte) ** 2
        fold_rows.append(dict(test_season=test_season, train_seasons=train_seasons,
                              n_rows=int(len(te)), n_games=int(te['gid'].nunique()),
                              n_dates=int(te['date'].nunique()),
                              y_mean=float(yte.mean()), market_p_mean=float(te['market_p'].mean()),
                              brier_raw_market=float(mr), brier_baseline=float(mb),
                              brier_challenger=float(mc), delta_brier=float(mc - mb),
                              delta_brier_ci=cluster_boot_mean_diff(diff, te['gid'].to_numpy())['ci'],
                              coef_vd1=float(bc[2]), baseline_coef_m=float(bb[1]),
                              baseline_intercept=float(bb[0]), challenger_coef_m=float(bc[1]),
                              challenger_intercept=float(bc[0])))
        preds.append(pd.DataFrame({'gid': te['gid'].to_numpy(), 'season': test_season,
                                   'stat': te['stat'].to_numpy(), 'y': yte,
                                   'p_base': pb, 'p_chal': pc, 'market_p': te['market_p'].to_numpy(),
                                   'diff_brier': diff, FACTOR_COL: te[FACTOR_COL].to_numpy()}))
    P = pd.concat(preds, ignore_index=True)
    pooled = cluster_boot_mean_diff(P['diff_brier'].to_numpy(), P['gid'].to_numpy())
    brier_base_pool = float(np.mean((P['p_base'] - P['y']) ** 2))
    brier_chal_pool = float(np.mean((P['p_chal'] - P['y']) ** 2))
    brier_raw_pool = float(np.mean((P['market_p'] - P['y']) ** 2))
    ll_base = float(-np.mean(P['y'] * np.log(np.clip(P['p_base'], 1e-9, 1)) +
                             (1 - P['y']) * np.log(np.clip(1 - P['p_base'], 1e-9, 1))))
    ll_chal = float(-np.mean(P['y'] * np.log(np.clip(P['p_chal'], 1e-9, 1)) +
                             (1 - P['y']) * np.log(np.clip(1 - P['p_chal'], 1e-9, 1))))
    # fixed descriptive terciles of venue_sog_dev: low <= -0.25, mid, high >= 0.25
    terc = {}
    for name, m in [('low_le_-0.25', P[FACTOR_COL].le(-0.25)),
                    ('mid', P[FACTOR_COL].gt(-0.25) & P[FACTOR_COL].lt(0.25)),
                    ('high_ge_0.25', P[FACTOR_COL].ge(0.25))]:
        sub = P[m]
        if len(sub) == 0:
            continue
        terc[name] = dict(n_rows=int(len(sub)), n_games=int(sub['gid'].nunique()),
                          hit_rate=float(sub['y'].mean()),
                          mean_market_p=float(sub['market_p'].mean()),
                          hit_minus_market_p=float(sub['y'].mean() - sub['market_p'].mean()),
                          delta_brier=float(sub['diff_brier'].mean()))
    return dict(stat=stat, n_rows=int(len(d)), n_games=int(d['gid'].nunique()),
                test_n_rows=int(len(P)), test_n_games=int(P['gid'].nunique()),
                folds=fold_rows,
                pooled=dict(n_rows=int(len(P)), n_games=int(P['gid'].nunique()),
                            delta_brier=pooled['effect'], delta_brier_ci=pooled['ci'],
                            boot_sd=pooled['boot_sd'], p_norm=pooled['p_norm'],
                            brier_raw_market=brier_raw_pool, brier_baseline=brier_base_pool,
                            brier_challenger=brier_chal_pool,
                            delta_logloss=float(ll_chal - ll_base)),
                terciles_descriptive=terc)


def box_eval(d, stat):
    ycol = f'y_{stat}'
    rate_col = 'point_rate60_prior' if stat == 'points' else 'sog_rate60_prior'
    db = d.dropna(subset=[FACTOR_COL, 'toi_prior', rate_col, ycol]).copy()
    db['vd1'] = (db[FACTOR_COL].astype(float) - FACTOR_CENTER) / FACTOR_SCALE
    db['mu0'] = np.maximum(db[rate_col].astype(float) * db['toi_prior'].astype(float) / 60.0, 1e-6)
    db['offset'] = np.log(db['mu0'])
    db['y'] = db[ycol].astype(float)
    fold_rows = []
    preds = []
    for test_season, train_seasons in FOLDS:
        tr = db[db['season'].isin(train_seasons)]
        te = db[db['season'] == test_season]
        Xb_tr = np.ones((len(tr), 1))
        Xc_tr = np.column_stack([np.ones(len(tr)), tr['vd1'].to_numpy()])
        Xb_te = np.ones((len(te), 1))
        Xc_te = np.column_stack([np.ones(len(te)), te['vd1'].to_numpy()])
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
                              loglik_baseline=float(llb.mean()),
                              loglik_challenger=float(llc.mean()),
                              delta_loglik_per_row=float(diff.mean()), ci=ci['ci'],
                              coef_vd1=float(bc[1]), irr_vd1=float(np.exp(bc[1])),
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
    dat = add_venue_sog_dev(dat_raw)
    con = con.merge(dat[['gid', 'pid', FACTOR_COL, 'n_prior_venue']],
                    on=['gid', 'pid'], how='left')
    # Pre-registered family: contracts SOG primary, box SOG, box points.
    con_sog = contract_eval(con, 'sog')
    print('contracts sog done', flush=True)
    con_pts = contract_eval(con, 'points')
    print('contracts points (descriptive) done', flush=True)
    sog = box_eval(dat, 'sog')
    print('box sog done', flush=True)
    pts = box_eval(dat, 'points')
    print('box points done', flush=True)
    result = dict(
        round=530, generated_utc=pd.Timestamp.utcnow().isoformat(),
        factor='NHL skater prior venue-specific SOG/60 divergence ((60*prior venue SOG - '
               'prior overall SOG/60 * prior venue TOI) / (prior venue TOI + 240), strictly PRIOR; '
               'per +0.50 SOG/60 above overall prior rate)',
        sample_id=SAMPLE_ID, seed=SEED, bootstrap_draws=B,
        factor_constants=dict(center=FACTOR_CENTER, scale=FACTOR_SCALE,
                              window_games=WINDOW_GAMES, min_prior_games=MIN_PRIOR_GAMES,
                              min_prior_toi=MIN_PRIOR_TOI, min_venue_games=MIN_VENUE_GAMES,
                              min_venue_toi=MIN_VENUE_TOI, venue_pseudo_toi=VENUE_PSEUDO_TOI),
        data_meta=dict(
            contracts_total_rows=int(len(con)),
            contracts_sog_usable_rows=con_sog['n_rows'],
            contracts_sog_usable_games=con_sog['n_games'],
            contracts_sog_test_rows=con_sog['test_n_rows'],
            contracts_sog_test_games=con_sog['test_n_games'],
            contracts_points_usable_rows=con_pts['n_rows'],
            contracts_points_usable_games=con_pts['n_games'],
            contracts_points_test_rows=con_pts['test_n_rows'],
            contracts_points_test_games=con_pts['test_n_games'],
            box_usable_rows_by_stat=dict(sog=sog['n_rows'], points=pts['n_rows']),
            box_test_rows_by_stat=dict(sog=sog['test_n_rows'], points=pts['test_n_rows']),
            box_test_games_by_stat=dict(sog=sog['test_n_games'], points=pts['test_n_games']),
        ),
        contracts_sog=con_sog, contracts_points_descriptive=con_pts,
        box_sog=sog, box_points=pts,
    )
    pvals = [con_sog['pooled']['p_norm'], sog['pooled']['p_norm'], pts['pooled']['p_norm']]
    adj = holm(pvals)
    looks = [
        (SAMPLE_ID, '530', 'contracts_sog_dBrier_vs_cal_market',
         con_sog['pooled']['delta_brier'], con_sog['pooled']['delta_brier_ci'],
         con_sog['test_n_rows'], con_sog['pooled']['boot_sd']),
        (SAMPLE_ID, '530', 'box_sog_dLL_per_row',
         sog['pooled']['delta_loglik_per_row'], sog['pooled']['ci'],
         sog['test_n_rows'], sog['pooled']['boot_sd']),
        (SAMPLE_ID, '530', 'box_points_dLL_per_row',
         pts['pooled']['delta_loglik_per_row'], pts['pooled']['ci'],
         pts['test_n_rows'], pts['pooled']['boot_sd']),
    ]
    look_rows = []
    for (sid, rnd, var, eff, ci, n, sd) in looks:
        if not (ci[0] < eff < ci[1]):
            ci = [eff - 1.96 * sd, eff + 1.96 * sd]
        row = look_ledger.register_look(sid, rnd, var, eff, tuple(ci), n)
        look_rows.append(row)
    result['looks_registered'] = look_rows
    result['multiplicity'] = dict(
        raw_p_norm=dict(contracts_sog_dBrier=pvals[0], box_sog_dLL=pvals[1],
                        box_points_dLL=pvals[2]),
        holm_p=dict(contracts_sog_dBrier=float(adj[0]), box_sog_dLL=float(adj[1]),
                    box_points_dLL=float(adj[2])),
        family_size=3,
    )
    with open(OUT / 'result.json', 'w') as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result['multiplicity'], indent=2))
    print('CONTRACTS SOG POOLED', json.dumps(result['contracts_sog']['pooled'], indent=2))
    print('CONTRACTS POINTS (descriptive) POOLED',
          json.dumps(result['contracts_points_descriptive']['pooled'], indent=2))
    print('BOX SOG POOLED', json.dumps(result['box_sog']['pooled'], indent=2))
    print('BOX POINTS POOLED', json.dumps(result['box_points']['pooled'], indent=2))


if __name__ == '__main__':
    main()
