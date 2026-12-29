"""Round 531 leak-corrected re-score.

Identical to score_round531.py except:
  - `route_proxy_prior` (current-game snap_pct * prior team pass rate) is REMOVED
    from the challenger feature list (see PREREG_CORRECTION.md).
  - separate sample_id `..._leakfix` in LOOK_LEDGER.
  - writes result_leakfix.json only.
Read-only on research/freebuff_runs/fs_nfl_contracts_features.parquet.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import lightgbm as lgb
from scipy import stats as _stats

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research' / 'model_continuous'))
import look_ledger  # noqa: E402

SEED = 20261235
B = 2000
SAMPLE_ID = 'nfl_gbdt_nonlinear_residual_fs_wf_2023_2025_leakfix'
POS_COLS = ['is_wr', 'is_te', 'is_rb']
FOLDS = [('2024', ['2023']), ('2025', ['2023', '2024'])]
MARKETS = [('player_receptions', 'receptions'),
           ('player_reception_yds', 'rec_yds'),
           ('player_rush_yds', 'rush_yds')]
LEAK_COL = 'route_proxy_prior'
PRIOR_FORM = [
    'targets_last', 'targets_ewm5', 'targets_ewm10', 'targets_ma3',
    'carries_last', 'carries_ewm5', 'carries_ewm10', 'carries_ma3',
    'receptions_last', 'receptions_ewm5', 'receptions_ewm10', 'receptions_ma3',
    'receiving_yards_last', 'receiving_yards_ewm5', 'receiving_yards_ewm10',
    'receiving_yards_ma3',
    'rushing_yards_last', 'rushing_yards_ewm5', 'rushing_yards_ewm10',
    'rushing_yards_ma3',
    'snap_pct_last', 'snap_pct_ewm5', 'snap_pct_ewm10', 'snap_pct_ma3',
    'offense_snaps_last', 'offense_snaps_ewm5', 'offense_snaps_ewm10',
    'offense_snaps_ma3',
    'target_share_last', 'target_share_ewm5', 'target_share_ewm10',
    'target_share_ma3',
    'air_yards_share_last', 'air_yards_share_ewm5', 'air_yards_share_ewm10',
    'air_yards_share_ma3',
    'wopr_last', 'wopr_ewm5', 'wopr_ewm10', 'wopr_ma3',
    'receiving_air_yards_last', 'receiving_air_yards_ewm5',
    'receiving_air_yards_ewm10', 'receiving_air_yards_ma3',
    'route_proxy_last', 'route_proxy_ewm5', 'route_proxy_ewm10',
    'route_proxy_ma3',
]
PRIOR_CTX = [
    'games_played_prior', 'season_game_num', 'team_pass_rate_ewm5',
    'team_pass_rate_ewm10', 'home_flag', 'team_spread', 'total_line',
    'team_implied_total', 'abs_spread', 'abs_spread_ge7', 'abs_spread_ge10',
    'is_favorite', 'dome', 'temp_f', 'wind_mph', 'wind_ge10', 'cold_le32',
    'bad_weather', 'div_game', 'weekday_night', 'team_rest', 'player_rest_days',
    'short_week', 'long_rest', 'is_qb', 'is_rb', 'is_wr', 'is_te',
]
BIN_FEATS = ['modal', 'alt_low', 'alt_high']
LGB_PARAMS = dict(
    objective='binary', num_leaves=15, learning_rate=0.02, n_estimators=300,
    min_child_samples=100, subsample=0.8, subsample_freq=1,
    colsample_bytree=0.7, reg_lambda=10.0, min_split_gain=0.0,
    random_state=SEED, bagging_seed=SEED, feature_fraction_seed=SEED,
    n_jobs=1, deterministic=True, force_col_wise=True, verbose=-1,
)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def fit_logistic(X, y, max_iter=80, tol=1e-9):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    beta = np.zeros(X.shape[1])
    beta[0] = np.log(max(y.mean(), 1e-6) / max(1 - y.mean(), 1e-6))
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -25, 25)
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
    eta = np.clip(np.asarray(X, dtype=float) @ beta, -25, 25)
    return 1.0 / (1.0 + np.exp(-eta))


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
    p_norm = float(2 * _stats.norm.sf(abs(est) / sd)) if sd > 0 else 1.0
    return dict(effect=est, ci=[float(lo), float(hi)], boot_sd=sd, p_norm=p_norm,
                n_games=int(G))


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


def build_panel(con):
    con = con.copy()
    con['m'] = logit(con['market_p'].to_numpy())
    con['line_f'] = con['line'].astype(float)
    for c in POS_COLS:
        con[c] = con[c].astype(float).fillna(0.0)
    con['modal'] = con['modal'].astype(float)
    con['alt_low'] = (con['alt_dir'] == 'low').astype(float)
    con['alt_high'] = (con['alt_dir'] == 'high').astype(float)
    con['market_p'] = con['market_p'].astype(float)
    con['y'] = con['y'].astype(float)
    con['season'] = con['season'].astype(int)
    return con


def eval_market(con, market, name):
    d = con[con['market'] == market].copy()
    d = d[d['y'].notna() & d['market_p'].notna() & d['line'].notna()]
    base_cols = ['m'] + POS_COLS + ['line_f']
    chal_cols = ['m', 'line_f'] + BIN_FEATS + PRIOR_FORM + PRIOR_CTX
    assert LEAK_COL not in chal_cols
    fol_rows = []
    preds = []
    for test_season, train_seasons in FOLDS:
        tr = d[d['season'].isin([int(s) for s in train_seasons])]
        te = d[d['season'] == int(test_season)].copy()
        assert set(tr['gid']).isdisjoint(set(te['gid'])), 'gid overlap across folds'
        assert len(tr) > 0 and len(te) > 0
        Xb_tr = np.column_stack([np.ones(len(tr))] + [tr[c].to_numpy() for c in base_cols])
        Xb_te = np.column_stack([np.ones(len(te))] + [te[c].to_numpy() for c in base_cols])
        ytr = tr['y'].to_numpy()
        yte = te['y'].to_numpy()
        bb = fit_logistic(Xb_tr, ytr)
        pb = pred_logistic(bb, Xb_te)
        clf = lgb.LGBMClassifier(**LGB_PARAMS)
        clf.fit(tr[chal_cols].astype(float), ytr)
        pc = clf.predict_proba(te[chal_cols].astype(float))[:, 1]
        diff = (pc - yte) ** 2 - (pb - yte) ** 2
        est = cluster_boot_mean_diff(diff, te['gid'].to_numpy())
        fol_rows.append(dict(
            test_season=int(test_season),
            train_seasons=[int(s) for s in train_seasons],
            n_rows=int(len(te)), n_games=int(te['gid'].nunique()),
            y_mean=float(yte.mean()),
            market_p_mean=float(te['market_p'].mean()),
            brier_raw_market=float(np.mean((te['market_p'].to_numpy() - yte) ** 2)),
            brier_baseline=float(np.mean((pb - yte) ** 2)),
            brier_challenger=float(np.mean((pc - yte) ** 2)),
            delta_brier=est['effect'], delta_brier_ci=est['ci'],
            p_norm=est['p_norm'],
        ))
        preds.append(pd.DataFrame({
            'gid': te['gid'].to_numpy(), 'season': int(test_season),
            'y': yte, 'market_p': te['market_p'].to_numpy(),
            'p_base': pb, 'p_chal': pc, 'diff_brier': diff,
            'modal': te['modal'].to_numpy(), 'line': te['line_f'].to_numpy(),
            'is_wr': te['is_wr'].to_numpy(), 'is_te': te['is_te'].to_numpy(),
            'is_rb': te['is_rb'].to_numpy(),
        }))
    P = pd.concat(preds, ignore_index=True)
    pooled = cluster_boot_mean_diff(P['diff_brier'].to_numpy(), P['gid'].to_numpy())
    Pmain = P[P['modal'] == 1]
    main_slice = None
    if len(Pmain) > 50:
        e = cluster_boot_mean_diff(Pmain['diff_brier'].to_numpy(),
                                   Pmain['gid'].to_numpy())
        main_slice = dict(n_rows=int(len(Pmain)), n_games=int(Pmain['gid'].nunique()),
                          delta_brier=e['effect'], ci=e['ci'], p_norm=e['p_norm'],
                          brier_raw_market=float(np.mean((Pmain['market_p'] - Pmain['y']) ** 2)),
                          brier_baseline=float(np.mean((Pmain['p_base'] - Pmain['y']) ** 2)),
                          brier_challenger=float(np.mean((Pmain['p_chal'] - Pmain['y']) ** 2)))
    by_pos = {}
    for pos, mask in [
        ('WR', P['is_wr'].to_numpy() == 1),
        ('TE', P['is_te'].to_numpy() == 1),
        ('RB', P['is_rb'].to_numpy() == 1),
        ('other', (P['is_wr'].to_numpy() + P['is_te'].to_numpy() + P['is_rb'].to_numpy()) == 0),
    ]:
        sub = P[mask]
        if len(sub) < 50:
            continue
        e = cluster_boot_mean_diff(sub['diff_brier'].to_numpy(), sub['gid'].to_numpy())
        by_pos[pos] = dict(n_rows=int(len(sub)), n_games=e['n_games'],
                           delta_brier=e['effect'], ci=e['ci'], p_norm=e['p_norm'],
                           hit=float(sub['y'].mean()),
                           market_p_mean=float(sub['market_p'].mean()))
    return dict(
        name=name, market=market,
        n_rows_usable=int(len(d)), n_games_usable=int(d['gid'].nunique()),
        n_rows_test=int(len(P)), n_games_test=int(P['gid'].nunique()),
        folds=fol_rows,
        pooled=dict(n_rows=int(len(P)), n_games=int(P['gid'].nunique()),
                    delta_brier=pooled['effect'], delta_brier_ci=pooled['ci'],
                    boot_sd=pooled['boot_sd'], p_norm=pooled['p_norm'],
                    brier_raw_market=float(np.mean((P['market_p'] - P['y']) ** 2)),
                    brier_baseline=float(np.mean((P['p_base'] - P['y']) ** 2)),
                    brier_challenger=float(np.mean((P['p_chal'] - P['y']) ** 2))),
        mainline_descriptive=main_slice,
        by_position_descriptive=by_pos,
    )


def main():
    cap = look_ledger.check_planned_looks({SAMPLE_ID: 3})
    print('look capacity:', json.dumps(cap), flush=True)
    con = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' /
                          'fs_nfl_contracts_features.parquet')
    # Leak diagnostics (provenance; outcome-free except y correlation reported separately)
    ident = np.isclose(con['route_proxy_prior'],
                       con['snap_pct'] * con['team_pass_rate_ewm5'])
    leak_diag = dict(
        route_proxy_prior_equals_current_snap_x_pass_frac=float(ident.mean()),
        route_proxy_prior_equals_last_frac=float(
            np.isclose(con['route_proxy_prior'], con['route_proxy_last']).mean()),
        corr_route_proxy_prior_with_y=float(
            np.corrcoef(con['route_proxy_prior'], con['y'].astype(float))[0, 1]),
        corr_route_proxy_last_with_y=float(
            np.corrcoef(con['route_proxy_last'], con['y'].astype(float))[0, 1]),
    )
    print('leak_diag:', json.dumps(leak_diag, indent=2), flush=True)
    con = build_panel(con)
    print('panel rows', len(con), 'games', con['gid'].nunique(), flush=True)
    res = {}
    for market, name in MARKETS:
        res[name] = eval_market(con, market, name)
        print(name, 'done', flush=True)
    result = dict(
        round=531, kind='leakfix_addendum',
        generated_utc=pd.Timestamp.now('UTC').isoformat(),
        factor=('Leak-corrected non-linear LightGBM residual challenger (route_proxy_prior '
                'removed; fixed hyperparameters) vs calibrated closing-market logistic '
                'baseline, walk-forward train 2023 -> test 2024 and 2023-24 -> test 2025'),
        sample_id=SAMPLE_ID, seed=SEED, bootstrap_draws=B,
        lgb_params=LGB_PARAMS, prior_form_features=PRIOR_FORM,
        prior_ctx_features=PRIOR_CTX, bin_features=BIN_FEATS,
        leak_diagnostic=leak_diag,
        data_meta=dict(
            panel_rows=int(len(con)), panel_games=int(con['gid'].nunique()),
            seasons=con['season'].value_counts().sort_index().to_dict(),
            market_rows=con['market'].value_counts().to_dict(),
        ),
        receptions=res['receptions'],
        rec_yds=res['rec_yds'],
        rush_yds=res['rush_yds'],
    )
    pvals = [res['receptions']['pooled']['p_norm'],
             res['rec_yds']['pooled']['p_norm'],
             res['rush_yds']['pooled']['p_norm']]
    adj = holm(pvals)
    looks = [
        (SAMPLE_ID, '531', 'leakfix_receptions_dBrier_vs_cal_market',
         res['receptions']['pooled']['delta_brier'],
         res['receptions']['pooled']['delta_brier_ci'],
         res['receptions']['n_rows_test'],
         res['receptions']['pooled']['boot_sd']),
        (SAMPLE_ID, '531', 'leakfix_rec_yds_dBrier_vs_cal_market',
         res['rec_yds']['pooled']['delta_brier'],
         res['rec_yds']['pooled']['delta_brier_ci'],
         res['rec_yds']['n_rows_test'],
         res['rec_yds']['pooled']['boot_sd']),
        (SAMPLE_ID, '531', 'leakfix_rush_yds_dBrier_vs_cal_market',
         res['rush_yds']['pooled']['delta_brier'],
         res['rush_yds']['pooled']['delta_brier_ci'],
         res['rush_yds']['n_rows_test'],
         res['rush_yds']['pooled']['boot_sd']),
    ]
    look_rows = []
    for (sid, rnd, var, eff, ci, n, sd) in looks:
        if not (ci[0] < eff < ci[1]):
            ci = [eff - 1.96 * sd, eff + 1.96 * sd]
        row = look_ledger.register_look(sid, rnd, var, eff, tuple(ci), n)
        look_rows.append(row)
    result['looks_registered'] = look_rows
    result['multiplicity'] = dict(
        raw_p_norm=dict(receptions=pvals[0], rec_yds=pvals[1], rush_yds=pvals[2]),
        holm_p=dict(receptions=float(adj[0]), rec_yds=float(adj[1]),
                    rush_yds=float(adj[2])),
        family_size=3,
    )
    with open(OUT / 'result_leakfix.json', 'w') as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result['multiplicity'], indent=2))
    for k in ['receptions', 'rec_yds', 'rush_yds']:
        print(k.upper(), 'POOLED', json.dumps(result[k]['pooled'], indent=2))
        for fr in result[k]['folds']:
            print('  fold', fr['test_season'], 'n', fr['n_rows'], 'games', fr['n_games'],
                  'y', round(fr['y_mean'], 4),
                  'dBrier', round(fr['delta_brier'], 7),
                  'raw', round(fr['brier_raw_market'], 6),
                  'base', round(fr['brier_baseline'], 6),
                  'chal', round(fr['brier_challenger'], 6))


if __name__ == '__main__':
    main()
