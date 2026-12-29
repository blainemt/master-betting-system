"""Round 535: full-season multi-season walk-forward test of a NON-LINEAR
LightGBM residual challenger (with time-based inner-series early stopping)
against the calibrated closing-market logit baseline on the NHL player-props
contract panel (bookmaker-close proxy).

Read-only on research/freebuff_runs/fs_nhl_contracts_features.parquet and
research/freebuff_runs/fs_nhl_dataset.parquet.
Writes result.json under round_535 only and registers 3 looks in LOOK_LEDGER.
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

SEED = 20261237
B = 2000
SAMPLE_ID = 'nhl_gbdt_nonlinear_residual_fs_wf_2023_2027'
FOLDS = [
    ('2024-25', ['2023-24']),
    ('2025-26', ['2023-24', '2024-25']),
    ('2026-27', ['2023-24', '2024-25', '2025-26']),
]
MARKETS = [('player_points', 'points'), ('player_shots_on_goal', 'sog')]

MARKET_FEATS = ['m_logit', 'line', 'modal', 'books']
OWN_FEATS = [
    'pos_D', 'home', 'rest', 'b2b', 'three_in_four', 'tz_shift', 'east_shift',
    'travel_km', 'trip_idx', 'homecoming', 'backup', 'goalie_b2b', 'g_workload',
    'pdo10', 'sh10', 'shot_minus_goal', 'comeback', 'pull_secs', 'en_gf', 'en_ga',
    'ppg_for', 'ppg_against', 'pens_drawn', 'block_rate', 'hits', 'fo_pct',
    'miss_toi_F', 'miss_toi_D', 'bottom_share', 'rink_sog', 'divisional',
    'close_p_ml', 'close_tot',
]
OPP_FEATS = [
    'opp_rest', 'opp_b2b', 'opp_three_in_four', 'opp_tz_shift', 'opp_east_shift',
    'opp_travel_km', 'opp_trip_idx', 'opp_homecoming', 'opp_backup',
    'opp_goalie_b2b', 'opp_g_workload', 'opp_pdo10', 'opp_sh10',
    'opp_shot_minus_goal', 'opp_comeback', 'opp_pull_secs', 'opp_en_gf',
    'opp_en_ga', 'opp_ppg_for', 'opp_ppg_against', 'opp_pens_drawn',
    'opp_block_rate', 'opp_hits', 'opp_fo_pct', 'opp_miss_toi_F', 'opp_miss_toi_D',
    'opp_bottom_share', 'opp_rink_sog', 'opp_divisional', 'opp_close_p_ml',
    'opp_close_tot',
]
FORM_FEATS = [
    'n_prior', 'team_rest_roll', 'team_gf10', 'team_ga10', 'team_sog_f10',
    'team_sog_a10', 'opp_team_gf10', 'opp_team_ga10', 'opp_team_sog_f10',
    'opp_team_sog_a10', 'player_rest', 'toi_prior', 'pp_toi_prior',
    'pp_share_prior', 'shifts_prior', 'ppg_prior', 'pp_unit_prior',
    'pp_unit_seconds_prior', 'toi_prior3', 'pp_toi_prior3', 'pp_share_prior3',
    'toi_trend', 'pp_share_trend', 'goal_rate60_prior', 'goal_rate60_prior3',
    'goal_rate60_career', 'assist_rate60_prior', 'assist_rate60_prior3',
    'assist_rate60_career', 'point_rate60_prior', 'point_rate60_prior3',
    'point_rate60_career', 'sog_rate60_prior', 'sog_rate60_prior3',
    'sog_rate60_career', 'has_pp_history', 'pp_unit_share_prior',
]
FEATS = MARKET_FEATS + OWN_FEATS + OPP_FEATS + FORM_FEATS
assert len(FEATS) == len(set(FEATS)), 'duplicate feature names'

RAW_COLS = ['gid', 'pid', 'season', 'date', 'market', 'stat', 'actual', 'y',
            'market_p', 'line', 'modal', 'books', 'pos_D'] + [
    c for c in FEATS if c not in ('m_logit', 'line', 'modal', 'books', 'pos_D')]

LGB_PARAMS = dict(
    objective='binary', num_leaves=15, learning_rate=0.03,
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


def build_panel(df):
    df = df.copy()
    df['market_p'] = df['market_p'].astype(float)
    df['line'] = df['line'].astype(float)
    df['y'] = df['y'].astype(float)
    df['actual'] = df['actual'].astype(float)
    df['m_logit'] = logit(df['market_p'].to_numpy())
    df['modal'] = df['modal'].astype(float)
    df['books'] = pd.to_numeric(df['books'], errors='coerce').astype(float)
    df['pos_D'] = pd.to_numeric(df['pos_D'], errors='coerce').astype(float)
    for c in FEATS:
        df[c] = pd.to_numeric(df[c], errors='coerce').astype(float)
    return df


def leakage_audit(df):
    """Mechanical audit: included features vs current-game columns."""
    rows = []
    for c in FEATS:
        v = df[c].to_numpy(dtype=float)
        ok = np.isfinite(v)
        if ok.sum() == 0:
            rows.append(dict(feature=c, all_nan=True))
            continue
        r_actual = float(np.corrcoef(v[ok], df['actual'].to_numpy()[ok])[0, 1]) \
            if np.std(v[ok]) > 0 else 0.0
        r_y = float(np.corrcoef(v[ok], df['y'].to_numpy()[ok])[0, 1]) \
            if np.std(v[ok]) > 0 else 0.0
        eq_actual = float((v[ok] == df['actual'].to_numpy()[ok]).mean())
        eq_y = float((v[ok] == df['y'].to_numpy()[ok]).mean())
        rows.append(dict(
            feature=c,
            r_actual=round(r_actual, 5), r_y=round(r_y, 5),
            eq_actual=round(eq_actual, 5), eq_y=round(eq_y, 5),
            n_uniq=int(len(np.unique(v[ok]))),
        ))
    flags = []
    for r in rows:
        if r.get('all_nan'):
            flags.append({'feature': r['feature'], 'reason': 'all_nan'})
            continue
        if abs(r['r_actual']) > 0.95 or abs(r['r_y']) > 0.95:
            flags.append({'feature': r['feature'], 'reason': 'high_corr_current_game'})
        if r['n_uniq'] <= 2 and r['eq_y'] > 0.95:
            flags.append({'feature': r['feature'], 'reason': 'binary_exact_match_outcome'})
        if r['n_uniq'] > 2 and r['eq_actual'] > 0.99:
            flags.append({'feature': r['feature'], 'reason': 'exact_match_actual'})

    # box-panel current-game check (merge on gid, pid)
    box = pd.read_parquet(
        ROOT / 'research' / 'freebuff_runs' / 'fs_nhl_dataset.parquet',
        columns=['gid', 'pid', 'cur_toi', 'y_sog'])
    box = box.drop_duplicates(['gid', 'pid'])
    m = df[['gid', 'pid', 'toi_prior', 'sog_rate60_prior']].merge(
        box, on=['gid', 'pid'], how='left')
    # contracts are per contract row; dedupe player-game for exact-match check
    m = m.drop_duplicates(['gid', 'pid'])
    checks = {}
    for feat, cur in [('toi_prior', 'cur_toi'), ('sog_rate60_prior', 'y_sog')]:
        v = m[feat].to_numpy(dtype=float)
        w = m[cur].to_numpy(dtype=float)
        ok = np.isfinite(v) & np.isfinite(w)
        if ok.sum():
            r = float(np.corrcoef(v[ok], w[ok])[0, 1]) if np.std(v[ok]) > 0 else 0.0
            eq = float((v[ok] == w[ok]).mean())
            checks[f'{feat}_vs_current_{cur}'] = dict(
                n=int(ok.sum()), r=round(r, 5), eq=round(eq, 5))
            if eq > 0.99:
                flags.append({'feature': feat,
                              'reason': f'exact_match_current_{cur}'})
    return rows, flags, checks


def eval_market(df, market, name):
    d = df[df['market'] == market].copy()
    d = d[d['y'].notna() & d['market_p'].notna() & d['line'].notna()]
    base_cols = ['m_logit', 'line']
    fol_rows = []
    preds = []
    for test_season, train_seasons in FOLDS:
        tr = d[d['season'].isin(train_seasons)].copy()
        te = d[d['season'] == test_season].copy()
        assert set(tr['gid']).isdisjoint(set(te['gid'])), 'gid overlap across folds'
        assert len(tr) > 0 and len(te) > 0
        # inner time-series validation on the most recent training season
        recent = train_seasons[-1]
        recent_dates = sorted(tr.loc[tr['season'] == recent, 'date'].unique())
        n_val = max(1, int(np.ceil(0.20 * len(recent_dates))))
        val_dates = set(recent_dates[-n_val:])
        inner_tr = tr[~((tr['season'] == recent) & (tr['date'].isin(val_dates)))]
        inner_va = tr[(tr['season'] == recent) & (tr['date'].isin(val_dates))]
        assert len(inner_tr) > 0 and len(inner_va) > 0
        assert set(inner_tr['gid']).isdisjoint(set(inner_va['gid']))
        # baseline: calibrated market logit on ALL training seasons
        Xb_tr = np.column_stack([np.ones(len(tr))] +
                                [tr[c].to_numpy(dtype=float) for c in base_cols])
        Xb_te = np.column_stack([np.ones(len(te))] +
                                [te[c].to_numpy(dtype=float) for c in base_cols])
        ytr = tr['y'].to_numpy()
        yte = te['y'].to_numpy()
        bb = fit_logistic(Xb_tr, ytr)
        pb = pred_logistic(bb, Xb_te)
        # challenger: LightGBM with early stopping on inner validation, then refit
        clf0 = lgb.LGBMClassifier(n_estimators=2000, **LGB_PARAMS)
        clf0.fit(inner_tr[FEATS].to_numpy(dtype=float), inner_tr['y'].to_numpy(),
                 eval_set=[(inner_va[FEATS].to_numpy(dtype=float),
                            inner_va['y'].to_numpy())],
                 eval_metric='binary_logloss',
                 callbacks=[lgb.early_stopping(50, verbose=False)])
        best_iter = int(clf0.best_iteration_ or 2000)
        best_iter = max(1, best_iter)
        clf = lgb.LGBMClassifier(n_estimators=best_iter, **LGB_PARAMS)
        clf.fit(tr[FEATS].to_numpy(dtype=float), ytr)
        pc = clf.predict_proba(te[FEATS].to_numpy(dtype=float))[:, 1]
        diff = (pc - yte) ** 2 - (pb - yte) ** 2
        est = cluster_boot_mean_diff(diff, te['gid'].to_numpy())
        fol_rows.append(dict(
            test_season=test_season, train_seasons=train_seasons,
            inner_val_dates=len(val_dates), inner_val_rows=int(len(inner_va)),
            best_iteration=best_iter,
            n_rows=int(len(te)), n_games=int(te['gid'].nunique()),
            y_mean=float(yte.mean()),
            market_p_mean=float(te['market_p'].mean()),
            p_base_mean=float(pb.mean()), p_chal_mean=float(pc.mean()),
            brier_raw_market=float(np.mean((te['market_p'].to_numpy() - yte) ** 2)),
            brier_baseline=float(np.mean((pb - yte) ** 2)),
            brier_challenger=float(np.mean((pc - yte) ** 2)),
            delta_brier=est['effect'], delta_brier_ci=est['ci'],
            p_norm=est['p_norm'],
            base_coefs=dict(zip(['intercept'] + base_cols,
                                [float(x) for x in bb])),
        ))
        preds.append(pd.DataFrame({
            'gid': te['gid'].to_numpy(), 'season': test_season,
            'market': market, 'y': yte,
            'market_p': te['market_p'].to_numpy(dtype=float),
            'line': te['line'].to_numpy(dtype=float),
            'modal': te['modal'].to_numpy(dtype=float),
            'pos_D': te['pos_D'].to_numpy(dtype=float),
            'p_base': pb, 'p_chal': pc, 'diff_brier': diff,
        }))
        print(f'  {name} fold {test_season}: n={len(te)} games={te["gid"].nunique()} '
              f'best_iter={best_iter} dBrier={est["effect"]:+.6f} '
              f'raw={fol_rows[-1]["brier_raw_market"]:.6f} '
              f'base={fol_rows[-1]["brier_baseline"]:.6f} '
              f'chal={fol_rows[-1]["brier_challenger"]:.6f}', flush=True)
    P = pd.concat(preds, ignore_index=True)
    pooled = cluster_boot_mean_diff(P['diff_brier'].to_numpy(), P['gid'].to_numpy())
    eps = 1e-12

    def _ll(p, y):
        p = np.clip(p, eps, 1 - eps)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))

    ll_base = float(_ll(P['p_base'].to_numpy(), P['y'].to_numpy()).mean())
    ll_chal = float(_ll(P['p_chal'].to_numpy(), P['y'].to_numpy()).mean())
    ll_raw = float(_ll(P['market_p'].to_numpy(), P['y'].to_numpy()).mean())
    return dict(
        name=name, market=market,
        n_rows_usable=int(len(d)),
        n_rows_test=int(len(P)), n_games_test=int(P['gid'].nunique()),
        folds=fol_rows,
        pooled=dict(
            n_rows=int(len(P)), n_games=int(P['gid'].nunique()),
            delta_brier=pooled['effect'], delta_brier_ci=pooled['ci'],
            boot_sd=pooled['boot_sd'], p_norm=pooled['p_norm'],
            y_mean=float(P['y'].mean()),
            market_p_mean=float(P['market_p'].mean()),
            brier_raw_market=float(np.mean(
                (P['market_p'].to_numpy() - P['y'].to_numpy()) ** 2)),
            brier_baseline=float(np.mean(
                (P['p_base'].to_numpy() - P['y'].to_numpy()) ** 2)),
            brier_challenger=float(np.mean(
                (P['p_chal'].to_numpy() - P['y'].to_numpy()) ** 2)),
            ll_raw_market=ll_raw, ll_baseline=ll_base, ll_challenger=ll_chal,
            delta_ll=ll_chal - ll_base,
        ),
    ), P


def main():
    cap = look_ledger.check_planned_looks({SAMPLE_ID: 3})
    print('look capacity:', json.dumps(cap), flush=True)
    raw = pd.read_parquet(
        ROOT / 'research' / 'freebuff_runs' / 'fs_nhl_contracts_features.parquet',
        columns=RAW_COLS)
    df = build_panel(raw)
    print('panel rows', len(df), 'games', df['gid'].nunique(),
          'seasons', df['season'].value_counts().sort_index().to_dict(),
          'features', len(FEATS), flush=True)
    audit_rows, flags, box_checks = leakage_audit(df)
    print('leakage audit flags:', json.dumps(flags), flush=True)
    print('box current-game checks:', json.dumps(box_checks), flush=True)
    if '--audit-only' in sys.argv:
        with open(OUT / 'leakage_audit_pre.json', 'w') as f:
            json.dump({'rows': audit_rows, 'flags': flags,
                       'box_checks': box_checks}, f, indent=2)
        return
    if flags:
        with open(OUT / 'leakage_audit_pre.json', 'w') as f:
            json.dump({'rows': audit_rows, 'flags': flags,
                       'box_checks': box_checks}, f, indent=2)
        raise SystemExit('LEAKAGE AUDIT FLAGGED FEATURES; write PREREG_CORRECTION '
                         'and rerun with corrected feature list.')
    res = {}
    P_all = {}
    for market, name in MARKETS:
        res[name], P = eval_market(df, market, name)
        P_all[name] = P
        print(name, 'done', flush=True)

    Pcat = pd.concat(P_all.values(), ignore_index=True)
    e_pool = cluster_boot_mean_diff(Pcat['diff_brier'].to_numpy(),
                                    Pcat['gid'].to_numpy())

    def _slice(sub, est):
        y = sub['y'].to_numpy()
        eps = 1e-12

        def ll(p):
            p = np.clip(p, eps, 1 - eps)
            return -(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()

        return dict(
            n_rows=int(len(sub)), n_games=int(sub['gid'].nunique()),
            delta_brier=est['effect'], delta_brier_ci=est['ci'],
            boot_sd=est['boot_sd'], p_norm=est['p_norm'],
            y_mean=float(y.mean()),
            market_p_mean=float(sub['market_p'].mean()),
            brier_raw_market=float(np.mean((sub['market_p'].to_numpy() - y) ** 2)),
            brier_baseline=float(np.mean((sub['p_base'].to_numpy() - y) ** 2)),
            brier_challenger=float(np.mean((sub['p_chal'].to_numpy() - y) ** 2)),
            ll_raw_market=float(ll(sub['market_p'].to_numpy())),
            ll_baseline=float(ll(sub['p_base'].to_numpy())),
            ll_challenger=float(ll(sub['p_chal'].to_numpy())),
        )

    look_defs = [
        ('player_points_dBrier_vs_cal_market',
         _slice(P_all['points'], cluster_boot_mean_diff(
             P_all['points']['diff_brier'].to_numpy(),
             P_all['points']['gid'].to_numpy()))),
        ('player_sog_dBrier_vs_cal_market',
         _slice(P_all['sog'], cluster_boot_mean_diff(
             P_all['sog']['diff_brier'].to_numpy(),
             P_all['sog']['gid'].to_numpy()))),
        ('pooled_dBrier_vs_cal_market', _slice(Pcat, e_pool)),
    ]
    pvals = [d['p_norm'] for _, d in look_defs]
    adj = holm(pvals)
    looks = []
    for (var, d), q in zip(look_defs, adj):
        d['holm_p'] = float(q)
        looks.append((SAMPLE_ID, '535', var, d['delta_brier'],
                      tuple(d['delta_brier_ci']), d['n_rows'], q))
    look_rows = []
    for (sid, rnd, var, eff, ci, n, q) in looks:
        if not (ci[0] < eff < ci[1]):
            ci = (eff - 1.96 * abs(eff - ci[0]), eff + 1.96 * abs(ci[1] - eff))
        row = look_ledger.register_look(sid, rnd, var, eff, tuple(ci), n)
        look_rows.append(row)

    # descriptive per-market and per-fold scores
    desc = {}
    for name, r in res.items():
        desc[name] = {
            'n_rows_test': r['n_rows_test'],
            'n_games_test': r['n_games_test'],
            'pooled_delta_brier': r['pooled']['delta_brier'],
            'pooled_delta_brier_ci': r['pooled']['delta_brier_ci'],
            'pooled_brier_raw_market': r['pooled']['brier_raw_market'],
            'pooled_brier_baseline': r['pooled']['brier_baseline'],
            'pooled_brier_challenger': r['pooled']['brier_challenger'],
            'fold_delta_brier': [f['delta_brier'] for f in r['folds']],
            'fold_signs_same': bool(
                all(f['delta_brier'] < 0 for f in r['folds']) or
                all(f['delta_brier'] > 0 for f in r['folds'])),
            'fold_best_iteration': [f['best_iteration'] for f in r['folds']],
        }

    # descriptive modal-only and position slices
    desc_slices = {}
    for name, P in P_all.items():
        sub_m = P[P['modal'] == 1]
        sub_d = P[P['pos_D'] == 1]
        for label, sub in [('modal_only', sub_m), ('pos_D', sub_d)]:
            if len(sub):
                est = cluster_boot_mean_diff(sub['diff_brier'].to_numpy(),
                                             sub['gid'].to_numpy())
                desc_slices[f'{name}__{label}'] = dict(
                    n_rows=int(len(sub)), n_games=int(sub['gid'].nunique()),
                    delta_brier=est['effect'], delta_brier_ci=est['ci'],
                    p_norm=est['p_norm'],
                    brier_raw_market=float(np.mean(
                        (sub['market_p'].to_numpy() - sub['y'].to_numpy()) ** 2)),
                    brier_baseline=float(np.mean(
                        (sub['p_base'].to_numpy() - sub['y'].to_numpy()) ** 2)),
                    brier_challenger=float(np.mean(
                        (sub['p_chal'].to_numpy() - sub['y'].to_numpy()) ** 2)),
                )

    result = dict(
        round=535, generated_utc=pd.Timestamp.utcnow().isoformat(),
        factor=('Non-linear LightGBM residual challenger (time-based inner-series '
                'early stopping, then full train refit) on strictly-prior NHL '
                'skater workload/role/rate + pregame team/context + '
                'logit(market_p)/line, vs calibrated closing-market logistic '
                'baseline (logit(market_p) + line), walk-forward train 2023-24 '
                '-> test 2024-25, +2024-25 -> test 2025-26, +2025-26 -> test '
                '2026-27; bookmaker-close proxy'),
        sample_id=SAMPLE_ID, seed=SEED, bootstrap_draws=B,
        lgb_params=dict(LGB_PARAMS, n_estimators_max=2000, early_stopping_rounds=50),
        features=FEATS,
        feature_count=len(FEATS),
        excluded_current_game_columns=[
            'actual', 'y', 'actual_book', 'actual_over_decimal',
            'actual_under_decimal', 'over_decimal', 'under_decimal', 'outcome_match',
            'join_ok', 'stat', 'player', 'event_id', 'season_year'],
        data_meta=dict(
            panel_rows=int(len(df)), panel_games=int(df['gid'].nunique()),
            seasons=df['season'].value_counts().sort_index().to_dict(),
            market_rows=df['market'].value_counts().to_dict(),
            dates_by_season={k: dict(min=str(v.min()), max=str(v.max()),
                                     n_dates=int(v.nunique()))
                             for k, v in df.groupby('season')['date']},
        ),
        leakage_audit=dict(
            n_features_audited=len(audit_rows), flags=flags,
            box_current_game_checks=box_checks,
            note='Mechanical audit of every included feature vs actual/y and '
                 'box current-game cur_toi/y_sog; no flags if flags is empty.'),
        markets=desc,
        player_points=look_defs[0][1],
        player_sog=look_defs[1][1],
        pooled=look_defs[2][1],
        descriptive_slices=desc_slices,
        multiplicity=dict(
            family_size=3,
            raw_p_norm={v: d['p_norm'] for v, d in look_defs},
            holm_p={v: d['holm_p'] for v, d in look_defs},
        ),
        looks_registered=look_rows,
    )
    with open(OUT / 'result.json', 'w') as f:
        json.dump(result, f, indent=2)
    with open(OUT / 'leakage_audit.json', 'w') as f:
        json.dump({'rows': audit_rows, 'flags': flags,
                   'box_checks': box_checks}, f, indent=2)
    print(json.dumps(result['multiplicity'], indent=2))
    for v, d in look_defs:
        print(v.upper(), json.dumps({k: d[k] for k in (
            'n_rows', 'n_games', 'y_mean', 'market_p_mean',
            'brier_raw_market', 'brier_baseline', 'brier_challenger',
            'delta_brier', 'delta_brier_ci', 'p_norm', 'holm_p')}, indent=2))
    print('descriptive markets:', json.dumps(desc, indent=2))
    print('descriptive slices:', json.dumps(desc_slices, indent=2))


if __name__ == '__main__':
    main()
