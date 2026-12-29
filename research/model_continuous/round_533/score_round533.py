"""Round 533: full-season multi-season walk-forward test of a NON-LINEAR
LightGBM residual challenger (with time-based inner-series early stopping)
against the calibrated closing-market logit baseline on the NBA player-props
panel (bookmaker-close no-vig proxy).

Read-only on research/freebuff_runs/fs_nba_base.parquet.
Writes result.json under round_533 only and registers 3 looks in LOOK_LEDGER.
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

SEED = 20261236
B = 2000
SAMPLE_ID = 'nba_gbdt_nonlinear_residual_fs_wf_2023_2026'
FOLDS = [('2024-25', ['2023-24']), ('2025-26', ['2023-24', '2024-25'])]
MARKETS = [('player_points', 'pts'), ('player_rebounds', 'reb'),
           ('player_assists', 'ast'), ('player_threes', 'tpm')]
SCORING = {'player_points', 'player_threes'}
NON_SCORING = {'player_rebounds', 'player_assists'}

MARKET_FEATS = ['m_logit', 'line', 'lead_min', 'nbooks_all', 'has_move',
                'open_minus_line', 'max_span', 'open_lead']
PRIOR_FEATS = [
    'n_prior', 'mean_stat', 'med_stat', 'sd_stat', 'cv', 'z_mean',
    'min_mean', 'min_sd', 'pct_min24', 'pct_min20', 'p_min_lt24', 'p_min_lt20',
    'prior_over_main',
] + [f'prior_hit_yes_{c}' for c in range(1, 7)] \
  + [f'prior_miss_yes_{c}' for c in range(1, 7)] \
  + [f'prior_hit_no_{c}' for c in range(1, 9)] \
  + [f'prior_miss_no_{c}' for c in range(1, 9)]
CTX_RAW = [
    'home', 'rest_days', 'b2b', 'three_in_four', 'four_in_six', 'five_in_eight',
    'games_last7', 'travel_miles', 'tz_shift', 'opp_rest_days', 'opp_b2b',
    'rest_adv', 'altitude_visitor', 'p_pf36', 'dvp_stat', 'pace_game',
    't_net_rtg', 'ot_net_rtg', 't_blowout_game', 't_garbage_game',
    'rating_home', 'rating_away', 'spread_proxy_home', 'blowout_proxy',
    'blowout_rate_prior',
]
ARCH_DUMMIES = ['arch_big', 'arch_creator', 'arch_shooter', 'arch_slasher']
FEATS = MARKET_FEATS + PRIOR_FEATS + CTX_RAW + ARCH_DUMMIES
RAW_COLS = ['gid', 'season', 'date_et', 'market', 'stat', 'nv_over', 'line',
            'actual', 'min', 'over', 'open_med', 'has_move', 'arch_pf'] + [
    c for c in (MARKET_FEATS + PRIOR_FEATS + CTX_RAW)
    if c not in ('m_logit', 'open_minus_line', 'line', 'actual', 'min', 'over')
] + [f'hit_yes_{c}' for c in range(1, 7)] + [f'hit_no_{c}' for c in range(1, 9)]
RAW_COLS = list(dict.fromkeys(RAW_COLS))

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
    df['market_p'] = df['nv_over'].astype(float)
    df['y'] = df['over'].astype(float)
    df['m_logit'] = logit(df['market_p'].to_numpy())
    df['line'] = df['line'].astype(float)
    df['over'] = df['over'].astype(float)
    df['actual'] = df['actual'].astype(float)
    df['min'] = df['min'].astype(float)
    df['has_move'] = df['has_move'].astype(float)
    df['open_minus_line'] = df['open_med'].astype(float) - df['line']
    ap = df['arch_pf'].astype(str)
    for d in ARCH_DUMMIES:
        df[d] = (ap == d.replace('arch_', '')).astype(float)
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
        r_min = float(np.corrcoef(v[ok], df['min'].to_numpy()[ok])[0, 1]) \
            if np.std(v[ok]) > 0 else 0.0
        r_over = float(np.corrcoef(v[ok], df['y'].to_numpy()[ok])[0, 1]) \
            if np.std(v[ok]) > 0 else 0.0
        eq_actual = float((v == df['actual'].to_numpy()).mean())
        eq_min = float((v == df['min'].to_numpy()).mean())
        eq_over = float((v == df['y'].to_numpy()).mean())
        hit_cols = [c2 for c2 in df.columns if c2.startswith('hit_yes_')
                    or c2.startswith('hit_no_')]
        max_eq_hit = 0.0
        for hc in hit_cols:
            h = df[hc].to_numpy(dtype=float)
            m = np.isfinite(h)
            if m.sum():
                max_eq_hit = max(max_eq_hit, float((v[m] == h[m]).mean()))
        rows.append(dict(
            feature=c,
            r_actual=round(r_actual, 5), r_min=round(r_min, 5),
            r_over=round(r_over, 5), eq_actual=round(eq_actual, 5),
            eq_min=round(eq_min, 5), eq_over=round(eq_over, 5),
            max_eq_hit=round(max_eq_hit, 5),
        ))
    flags = []
    for r in rows:
        if r.get('all_nan'):
            flags.append({'feature': r['feature'], 'reason': 'all_nan'})
            continue
        v = df[r['feature']].to_numpy(dtype=float)
        v = v[np.isfinite(v)]
        nuniq = len(np.unique(v))
        if abs(r['r_actual']) > 0.95 or abs(r['r_min']) > 0.95:
            flags.append({'feature': r['feature'], 'reason': 'high_corr_current_game'})
        if nuniq <= 2 and (r['eq_over'] > 0.95 or r['max_eq_hit'] > 0.95):
            flags.append({'feature': r['feature'], 'reason': 'binary_exact_match_outcome'})
        if nuniq > 2 and (r['eq_actual'] > 0.99 or r['eq_min'] > 0.99):
            flags.append({'feature': r['feature'], 'reason': 'exact_match_actual_or_min'})
    return rows, flags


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
        recent_dates = sorted(tr.loc[tr['season'] == recent, 'date_et'].unique())
        n_val = max(1, int(np.ceil(0.20 * len(recent_dates))))
        val_dates = set(recent_dates[-n_val:])
        inner_tr = tr[~((tr['season'] == recent) & (tr['date_et'].isin(val_dates)))]
        inner_va = tr[(tr['season'] == recent) & (tr['date_et'].isin(val_dates))]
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
        ROOT / 'research' / 'freebuff_runs' / 'fs_nba_base.parquet',
        columns=RAW_COLS)
    df = build_panel(raw)
    print('panel rows', len(df), 'games', df['gid'].nunique(),
          'seasons', df['season'].value_counts().sort_index().to_dict(),
          flush=True)
    audit_rows, flags = leakage_audit(df)
    print('leakage audit flags:', json.dumps(flags), flush=True)
    if flags:
        with open(OUT / 'leakage_audit_pre.json', 'w') as f:
            json.dump({'rows': audit_rows, 'flags': flags}, f, indent=2)
        raise SystemExit('LEAKAGE AUDIT FLAGGED FEATURES; write PREREG_CORRECTION '
                         'and rerun with corrected feature list.')
    res = {}
    P_all = {}
    for market, name in MARKETS:
        res[name], P = eval_market(df, market, name)
        P_all[name] = P
        print(name, 'done', flush=True)

    Pcat = pd.concat(P_all.values(), ignore_index=True)
    scoring = Pcat[Pcat['market'].isin(SCORING)]
    nonscoring = Pcat[Pcat['market'].isin(NON_SCORING)]
    e_pool = cluster_boot_mean_diff(Pcat['diff_brier'].to_numpy(),
                                    Pcat['gid'].to_numpy())
    e_sc = cluster_boot_mean_diff(scoring['diff_brier'].to_numpy(),
                                  scoring['gid'].to_numpy())
    e_ns = cluster_boot_mean_diff(nonscoring['diff_brier'].to_numpy(),
                                  nonscoring['gid'].to_numpy())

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
        ('pooled_dBrier_vs_cal_market', _slice(Pcat, e_pool)),
        ('scoring_markets_dBrier_vs_cal_market', _slice(scoring, e_sc)),
        ('non_scoring_markets_dBrier_vs_cal_market', _slice(nonscoring, e_ns)),
    ]
    pvals = [d['p_norm'] for _, d in look_defs]
    adj = holm(pvals)
    looks = []
    for (var, d), q in zip(look_defs, adj):
        d['holm_p'] = float(q)
        looks.append((SAMPLE_ID, '533', var, d['delta_brier'],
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
        }

    result = dict(
        round=533, generated_utc=pd.Timestamp.utcnow().isoformat(),
        factor=('Non-linear LightGBM residual challenger (time-based inner-series '
                'early stopping, then full train refit) on strictly-prior NBA '
                'player-summary + pregame context + logit(market_p)/line, vs '
                'calibrated closing-market logistic baseline (logit(nv_over) + line), '
                'walk-forward train 2023-24 -> test 2024-25 and train 2023-24..24-25 '
                '-> test 2025-26; bookmaker-close no-vig proxy'),
        sample_id=SAMPLE_ID, seed=SEED, bootstrap_draws=B,
        lgb_params=dict(LGB_PARAMS, n_estimators_max=2000, early_stopping_rounds=50),
        features=FEATS,
        feature_count=len(FEATS),
        excluded_current_game_columns=[
            'actual', 'over', 'min', 'pts', 'reb', 'ast', 'tpm', 'pf_actual',
            'min_actual', 'margin_actual', 'blowout_sens', 'starter_pf', 'posg_pf',
            'hit_yes_*', 'hit_no_*', 'alt_line_*', 'p_implied_*', 'z_alt_*',
            'best_po', 'best_pu', 'po', 'pu', 'move'],
        data_meta=dict(
            panel_rows=int(len(df)), panel_games=int(df['gid'].nunique()),
            seasons=df['season'].value_counts().sort_index().to_dict(),
            market_rows=df['market'].value_counts().to_dict(),
        ),
        leakage_audit=dict(
            n_features_audited=len(audit_rows), flags=flags,
            note='Mechanical audit of every included feature vs actual/over/min and '
                 'all hit_* columns; no flags if flags is empty.'),
        markets=desc,
        pooled=look_defs[0][1],
        scoring_markets=look_defs[1][1],
        non_scoring_markets=look_defs[2][1],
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
        json.dump({'rows': audit_rows, 'flags': flags}, f, indent=2)
    print(json.dumps(result['multiplicity'], indent=2))
    for v, d in look_defs:
        print(v.upper(), json.dumps({k: d[k] for k in (
            'n_rows', 'n_games', 'y_mean', 'market_p_mean',
            'brier_raw_market', 'brier_baseline', 'brier_challenger',
            'delta_brier', 'delta_brier_ci', 'p_norm', 'holm_p')}, indent=2))
    print('descriptive markets:', json.dumps(desc, indent=2))


if __name__ == '__main__':
    main()
