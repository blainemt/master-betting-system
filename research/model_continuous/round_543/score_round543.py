"""Round 543: full-season multi-season walk-forward BIVARIATE GAUSSIAN COPULA
decomposition on SAME-GAME CROSS-PLAYER CROSS-MARKET prop pairs from the NBA,
NHL and NFL closing-line panels (bookmaker-close no-vig proxy).

Pair family: two DIFFERENT players (same team or opponents) in the same game,
two DIFFERENT markets. Challenger: bivariate Gaussian copula anchored at each
row's closing main-line probability, with latent correlation rho fitted by
training-only composite (pairwise) MLE on the 2x2 over/under joint cells.
Baseline: independence product of the same closing marginals.

Read-only inputs. Writes result.json under round_543 and registers 3 looks in
LOOK_LEDGER.jsonl. No real Kalshi ask is used.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as _stats
from scipy.optimize import minimize_scalar
from scipy.special import ndtr, ndtri

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research' / 'model_continuous'))
import look_ledger  # noqa: E402

SEED = 20265431
B = 2000
SAMPLE_ID = 'cross_player_cross_market_copula_fs_wf_2023_2026'
CHUNK = 50000

# Gauss-Legendre nodes for the bivariate normal CDF integral over t in [0, rho]
GL_X, GL_W = np.polynomial.legendre.leggauss(24)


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


def cluster_boot_mean_diff(diff, cluster, B=B, seed=SEED):
    diff = np.asarray(diff, dtype=float)
    codes, uniq = pd.factorize(pd.Series(np.asarray(cluster)))
    sums = np.bincount(codes, weights=diff)
    cnts = np.bincount(codes).astype(float)
    G = len(cnts)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)
    est = float(sums.sum() / cnts.sum())
    sd = float(np.std(boot, ddof=1))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_norm = float(2 * _stats.norm.sf(abs(est) / sd)) if sd > 0 else 1.0
    return dict(effect=est, ci=[float(lo), float(hi)], boot_sd=sd,
                p_norm=p_norm, n_games=int(G))


def bvnorm_cdf_raw(h, k, rho):
    """Phi_2(h, k; rho) for arrays already small enough for quadrature."""
    h = np.asarray(h, dtype=float)
    k = np.asarray(k, dtype=float)
    base = ndtr(h) * ndtr(k)
    if rho == 0.0:
        return base
    t = 0.5 * rho * (GL_X + 1.0)               # nodes over [0, rho]
    w = 0.5 * rho * GL_W
    denom = 1.0 - t ** 2
    exponent = -(h[:, None] ** 2 - 2.0 * h[:, None] * k[:, None] * t[None, :]
                 + k[:, None] ** 2) / (2.0 * denom[None, :])
    f = np.exp(exponent) / (2.0 * np.pi * np.sqrt(denom)[None, :])
    integral = (f * w[None, :]).sum(axis=1)
    return base + integral


def bvnorm_cdf(h, k, rho):
    """Chunked wrapper to keep peak memory small on ~1M-row groups."""
    h = np.asarray(h, dtype=float)
    k = np.asarray(k, dtype=float)
    if len(h) <= CHUNK:
        return bvnorm_cdf_raw(h, k, rho)
    out = np.empty(len(h), dtype=float)
    for start in range(0, len(h), CHUNK):
        stop = min(start + CHUNK, len(h))
        out[start:stop] = bvnorm_cdf_raw(h[start:stop], k[start:stop], rho)
    return out


def copula_cells(p_a, p_b, rho):
    """4-cell joint probabilities for Gaussian copula anchored at marginals."""
    p_a = np.clip(np.asarray(p_a, dtype=float), 1e-9, 1 - 1e-9)
    p_b = np.clip(np.asarray(p_b, dtype=float), 1e-9, 1 - 1e-9)
    z_a = ndtri(p_a)
    z_b = ndtri(p_b)
    p11 = bvnorm_cdf(z_a, z_b, rho)
    lo = np.maximum(0.0, p_a + p_b - 1.0)
    hi = np.minimum(p_a, p_b)
    p11 = np.clip(p11, lo, hi)
    p10 = p_a - p11
    p01 = p_b - p11
    p00 = 1.0 - p_a - p_b + p11
    return np.stack([p11, p10, p01, p00], axis=1)


def indep_cells(p_a, p_b):
    p_a = np.asarray(p_a, dtype=float)
    p_b = np.asarray(p_b, dtype=float)
    return np.stack([p_a * p_b, p_a * (1 - p_b),
                     (1 - p_a) * p_b, (1 - p_a) * (1 - p_b)], axis=1)


def cell_index(y_a, y_b):
    """0=(over,over),1=(over,under),2=(under,over),3=(under,under)."""
    y_a = np.asarray(y_a, dtype=int)
    y_b = np.asarray(y_b, dtype=int)
    return np.where(y_a == 1, np.where(y_b == 1, 0, 1), np.where(y_b == 1, 2, 3))


def fit_rho(p_a, p_b, y_a, y_b):
    """Training-only composite (pairwise) MLE of Gaussian copula rho."""
    idx = cell_index(y_a, y_b)
    n = len(idx)

    def neg_ll(rho):
        total = 0.0
        for start in range(0, n, CHUNK):
            stop = min(start + CHUNK, n)
            cells = copula_cells(p_a[start:stop], p_b[start:stop], rho)
            prob = cells[np.arange(stop - start), idx[start:stop]]
            total += -float(np.sum(np.log(np.clip(prob, 1e-12, 1.0))))
        return total

    opt = minimize_scalar(neg_ll, bounds=(-0.95, 0.95), method='bounded',
                          options={'xatol': 1e-5})
    return float(opt.x), float(-opt.fun), int(n)


def joint_scores(cells, idx):
    onehot = np.eye(4)[idx]
    brier = np.sum((cells - onehot) ** 2, axis=1)
    ll = -np.log(np.clip(cells[np.arange(len(idx)), idx], 1e-6, 1 - 1e-6))
    return brier, ll


def build_sport_pairs(sport):
    """Return long table of same-game cross-player cross-market pairs."""
    if sport == 'nba':
        df = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nba_base.parquet',
                             columns=['gid', 'pid', 'season', 'market', 'team',
                                      'line', 'nv_over', 'actual', 'over'])
        pcol = 'nv_over'
        df['season'] = df['season'].astype(str)
        ycheck = ((df['actual'] > df['line']).astype(int) == df['over']).mean()
    elif sport == 'nhl':
        df = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' /
                             'fs_nhl_contracts_features.parquet',
                             columns=['gid', 'pid', 'season', 'market', 'line',
                                      'modal', 'market_p', 'actual', 'y'])
        df = df[df['modal'] == True].copy()
        teams = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' /
                                'fs_nhl_dataset.parquet',
                                columns=['gid', 'pid', 'team']).drop_duplicates(
                                    ['gid', 'pid', 'team'])
        df = df.merge(teams, on=['gid', 'pid'], how='left')
        pcol = 'market_p'
        df['season'] = df['season'].astype(str)
        ycheck = ((df['actual'] > df['line']).astype(int) == df['y']).mean()
    elif sport == 'nfl':
        df = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' /
                             'fs_nfl_contracts_features.parquet',
                             columns=['gid', 'pid', 'season', 'market', 'line',
                                      'modal', 'market_p', 'actual', 'y',
                                      'home_flag', 'home_team', 'away_team'])
        df = df[df['modal'] == True].copy()
        df['team'] = np.where(df['home_flag'] == 1, df['home_team'], df['away_team'])
        pcol = 'market_p'
        df['season'] = df['season'].astype(str)
        ycheck = ((df['actual'] > df['line']).astype(int) == df['y']).mean()
    else:
        raise ValueError(sport)

    df['gid'] = df['gid'].astype(str)
    df['pid'] = df['pid'].astype(str)
    df = df.dropna(subset=['line', 'actual', pcol, 'team'])
    df = df[(df[pcol] > 0) & (df[pcol] < 1)]
    df = df.drop_duplicates(['gid', 'pid', 'market'])
    df['y'] = (df['actual'] > df['line']).astype(int)
    assert ycheck == 1.0, (sport, ycheck)

    frames = []
    for gid, g in df.groupby('gid', sort=False):
        # sort by (market, pid) so the earlier market is always A
        g = g.sort_values(['market', 'pid'], kind='mergesort')
        m = len(g)
        if m < 2:
            continue
        order = np.arange(m)
        p = g[pcol].to_numpy()[order]
        y = g['y'].to_numpy()[order]
        t = g['team'].to_numpy()[order]
        pid = g['pid'].to_numpy()[order]
        mk = g['market'].to_numpy()[order]
        iu, ju = np.triu_indices(m, k=1)
        mask = (pid[iu] != pid[ju]) & (mk[iu] != mk[ju])
        iu, ju = iu[mask], ju[mask]
        if len(iu) == 0:
            continue
        assert (mk[iu] < mk[ju]).all()
        assert (pid[iu] != pid[ju]).all()
        frames.append(pd.DataFrame({
            'gid': gid,
            'season': g['season'].iloc[0],
            'market_a': mk[iu],
            'market_b': mk[ju],
            'market_pair': mk[iu] + '|' + mk[ju],
            'relationship': np.where(t[iu] == t[ju], 'same_team', 'opponent'),
            'p_a': p[iu], 'p_b': p[ju],
            'y_a': y[iu], 'y_b': y[ju],
        }))
    res = pd.concat(frames, ignore_index=True)
    return res


FOLDS = {
    'nba': [(1, '2024-25', ['2023-24']),
            (2, '2025-26', ['2023-24', '2024-25'])],
    'nhl': [(1, '2024-25', ['2023-24']),
            (2, '2025-26', ['2023-24', '2024-25']),
            (3, '2026-27', ['2023-24', '2024-25', '2025-26'])],
    'nfl': [(1, '2024', ['2023']),
            (2, '2025', ['2023', '2024'])],
}


def score_sport(sport):
    pairs_df = build_sport_pairs(sport)
    folds = FOLDS[sport]
    fold_meta = []
    rho_rows = []
    test_frames = []

    for fold_id, test_season, train_seasons in folds:
        test_parts = []
        for (relationship, market_pair), sub in pairs_df.groupby(
                ['relationship', 'market_pair'], sort=True):
            train = sub[sub['season'].isin(train_seasons)]
            test = sub[sub['season'] == test_season].copy()
            if len(train) == 0 or len(test) == 0:
                continue
            assert len(set(train['gid']) & set(test['gid'])) == 0
            p_a_t = train['p_a'].to_numpy()
            p_b_t = train['p_b'].to_numpy()
            y_a_t = train['y_a'].to_numpy()
            y_b_t = train['y_b'].to_numpy()
            rho, ll, n_train = fit_rho(p_a_t, p_b_t, y_a_t, y_b_t)
            rho_rows.append(dict(sport=sport, fold=fold_id, relationship=relationship,
                                 market_pair=market_pair, rho=rho, train_ll=ll,
                                 n_train=int(n_train),
                                 train_seasons=[str(s) for s in train_seasons],
                                 test_season=str(test_season)))
            p_a = test['p_a'].to_numpy()
            p_b = test['p_b'].to_numpy()
            y_a = test['y_a'].to_numpy()
            y_b = test['y_b'].to_numpy()
            idx = cell_index(y_a, y_b)
            cells_cop = copula_cells(p_a, p_b, rho)
            cells_ind = indep_cells(p_a, p_b)
            brier_cop, ll_cop = joint_scores(cells_cop, idx)
            brier_ind, ll_ind = joint_scores(cells_ind, idx)
            y_both = (y_a * y_b).astype(float)
            both_brier_cop = (cells_cop[:, 0] - y_both) ** 2
            both_brier_ind = (cells_ind[:, 0] - y_both) ** 2
            train_idx = cell_index(y_a_t, y_b_t)
            emp = np.bincount(train_idx, minlength=4).astype(float)
            emp = emp / emp.sum()
            cells_emp = np.tile(emp, (len(test), 1))
            brier_emp, ll_emp = joint_scores(cells_emp, idx)
            test['fold'] = fold_id
            test['rho'] = rho
            test['idx'] = idx
            test['y_both'] = y_both
            test['brier_cop'] = brier_cop
            test['brier_ind'] = brier_ind
            test['d_brier'] = brier_cop - brier_ind
            test['ll_cop'] = ll_cop
            test['ll_ind'] = ll_ind
            test['d_ll'] = ll_cop - ll_ind
            test['d_both_brier'] = both_brier_cop - both_brier_ind
            test['brier_emp'] = brier_emp
            test['d_emp_brier'] = brier_cop - brier_emp
            test['p11_cop'] = cells_cop[:, 0]
            test['p11_ind'] = cells_ind[:, 0]
            test_parts.append(test)
        if test_parts:
            tf = pd.concat(test_parts, ignore_index=True)
            tf['sport'] = sport
            test_frames.append(tf)
        fold_meta.append(dict(fold=fold_id, test_season=str(test_season),
                              train_seasons=[str(s) for s in train_seasons]))
    test_long = pd.concat(test_frames, ignore_index=True)
    return pairs_df, test_long, rho_rows, fold_meta


def metrics_for(sub):
    e = cluster_boot_mean_diff(sub['d_brier'].to_numpy(), sub['gid'].to_numpy())
    e_ll = cluster_boot_mean_diff(sub['d_ll'].to_numpy(), sub['gid'].to_numpy())
    out = dict(
        n=int(len(sub)), n_games=int(sub['gid'].nunique()),
        delta_brier=e['effect'], delta_brier_ci=e['ci'],
        boot_sd=e['boot_sd'], p_norm=e['p_norm'],
        delta_logloss=e_ll['effect'], delta_logloss_ci=e_ll['ci'],
        delta_logloss_p=e_ll['p_norm'],
        brier_copula=float(sub['brier_cop'].mean()),
        brier_indep=float(sub['brier_ind'].mean()),
        ll_copula=float(sub['ll_cop'].mean()),
        ll_indep=float(sub['ll_ind'].mean()),
        hit_joint=float((sub['y_a'] * sub['y_b']).mean()),
    )
    return out


def main():
    cap = look_ledger.check_planned_looks({SAMPLE_ID: 3})
    print('look capacity:', json.dumps(cap), flush=True)

    # preflight: bivariate normal quadrature accuracy vs scipy
    rng = np.random.default_rng(7)
    h = rng.normal(size=200)
    k = rng.normal(size=200)
    errs = []
    for rho in (-0.6, -0.2, 0.0, 0.3, 0.8):
        approx = bvnorm_cdf(h, k, rho)
        exact = np.array([_stats.multivariate_normal.cdf([hi, ki], mean=[0, 0],
                          cov=[[1, rho], [rho, 1]]) for hi, ki in zip(h, k)])
        errs.append(float(np.max(np.abs(approx - exact))))
    max_bv_err = max(errs)
    print('bvnorm max abs err vs scipy:', max_bv_err, flush=True)
    assert max_bv_err < 1e-6

    data = {}
    checks = {'bvnorm_max_abs_err_vs_scipy': max_bv_err}
    for sport in ['nba', 'nhl', 'nfl']:
        pairs_df, test_long, rho_rows, fold_meta = score_sport(sport)
        data[sport] = dict(pairs_df=pairs_df, test_long=test_long,
                           rho_rows=rho_rows, fold_meta=fold_meta)
        print(f'{sport}: total_pairs={len(pairs_df)} test_rows={len(test_long)} '
              f'games={test_long["gid"].nunique()} '
              f'rhos={[(r["relationship"], r["market_pair"], r["fold"], round(r["rho"],4)) for r in rho_rows]}',
              flush=True)

    # ---- registered looks (3): pooled joint Brier per sport, all cross-player cross-market pairs
    looks = {}
    for sport in ['nba', 'nhl', 'nfl']:
        sub = data[sport]['test_long']
        looks[sport] = metrics_for(sub)

    names = [
        ('nba_cross_player_cross_market_joint_brier_copula_minus_indep', looks['nba']),
        ('nhl_cross_player_cross_market_joint_brier_copula_minus_indep', looks['nhl']),
        ('nfl_cross_player_cross_market_joint_brier_copula_minus_indep', looks['nfl']),
    ]
    pvals = [m['p_norm'] for _, m in names]
    adj = holm(pvals)
    look_rows = []
    for (name, m), q in zip(names, adj):
        m['holm_p'] = float(q)
        ci = (m['delta_brier_ci'][0], m['delta_brier_ci'][1])
        if not (ci[0] < m['delta_brier'] < ci[1]):
            ci = (m['delta_brier'] - 1.96 * abs(m['delta_brier'] - ci[0]),
                  m['delta_brier'] + 1.96 * abs(ci[1] - m['delta_brier']))
        row = look_ledger.register_look(SAMPLE_ID, '543', name,
                                        float(m['delta_brier']), tuple(ci), int(m['n']))
        look_rows.append(row)
        print(f"look {name}: n={m['n']} games={m['n_games']} dBrier={m['delta_brier']:+.6f} "
              f"CI=[{m['delta_brier_ci'][0]:+.6f},{m['delta_brier_ci'][1]:+.6f}] "
              f"p={m['p_norm']:.3g} Holm={q:.3g}", flush=True)

    # ---- descriptive breakdowns
    descriptive = {}
    for sport in ['nba', 'nhl', 'nfl']:
        sub_all = data[sport]['test_long']
        sub = sub_all
        e_ll = cluster_boot_mean_diff(sub['d_ll'].to_numpy(), sub['gid'].to_numpy())
        e_both = cluster_boot_mean_diff(sub['d_both_brier'].to_numpy(), sub['gid'].to_numpy())
        e_emp = cluster_boot_mean_diff(sub['d_emp_brier'].to_numpy(), sub['gid'].to_numpy())
        # game-equal sensitivity: average per-game mean, then bootstrap games
        gm = sub.groupby('gid')[['d_brier', 'd_ll']].mean().reset_index()
        e_ge_b = cluster_boot_mean_diff(gm['d_brier'].to_numpy(), gm['gid'].to_numpy())
        e_ge_ll = cluster_boot_mean_diff(gm['d_ll'].to_numpy(), gm['gid'].to_numpy())
        # relationship splits (descriptive)
        by_rel = {}
        for rel, g in sub.groupby('relationship', sort=True):
            eg = cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['gid'].to_numpy())
            eg_ll = cluster_boot_mean_diff(g['d_ll'].to_numpy(), g['gid'].to_numpy())
            by_rel[str(rel)] = dict(
                n=int(len(g)), n_games=int(g['gid'].nunique()),
                delta_brier=eg['effect'], delta_brier_ci=eg['ci'],
                p_norm=eg['p_norm'],
                delta_logloss=eg_ll['effect'], delta_logloss_ci=eg_ll['ci'],
                brier_copula=float(g['brier_cop'].mean()),
                brier_indep=float(g['brier_ind'].mean()),
                hit_joint=float(g['y_both'].mean()),
            )
        # per fold descriptor (for same-sign criterion)
        by_fold = {}
        for fold, g in sub.groupby('fold', sort=True):
            ef = cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['gid'].to_numpy())
            by_fold[str(fold)] = dict(
                n=int(len(g)), n_games=int(g['gid'].nunique()),
                delta_brier=ef['effect'], delta_brier_ci=ef['ci'],
                p_norm=ef['p_norm'],
                brier_copula=float(g['brier_cop'].mean()),
                brier_indep=float(g['brier_ind'].mean()),
            )
        # per relationship x market_pair x fold
        per_cell = {}
        for (rel, mp, fold), g in sub.groupby(
                ['relationship', 'market_pair', 'fold'], sort=True):
            eg = cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['gid'].to_numpy())
            per_cell[f'{rel}|{mp}|fold{fold}'] = dict(
                n=int(len(g)), n_games=int(g['gid'].nunique()),
                delta_brier=eg['effect'], delta_brier_ci=eg['ci'],
                p_norm=eg['p_norm'],
                rho=float(g['rho'].iloc[0]),
                brier_copula=float(g['brier_cop'].mean()),
                brier_indep=float(g['brier_ind'].mean()),
                hit_joint=float(g['y_both'].mean()),
                mean_p11_copula=float(g['p11_cop'].mean()),
                mean_p11_indep=float(g['p11_ind'].mean()),
            )
        # per relationship x market_pair (pooled folds, descriptive)
        per_rel_mkt = {}
        for (rel, mp), g in sub.groupby(['relationship', 'market_pair'], sort=True):
            eg = cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['gid'].to_numpy())
            eg_ll = cluster_boot_mean_diff(g['d_ll'].to_numpy(), g['gid'].to_numpy())
            per_rel_mkt[f'{rel}|{mp}'] = dict(
                n=int(len(g)), n_games=int(g['gid'].nunique()),
                delta_brier=eg['effect'], delta_brier_ci=eg['ci'],
                p_norm=eg['p_norm'],
                delta_logloss=eg_ll['effect'], delta_logloss_ci=eg_ll['ci'],
                hit_joint=float(g['y_both'].mean()),
                mean_p11_copula=float(g['p11_cop'].mean()),
                mean_p11_indep=float(g['p11_ind'].mean()),
            )
        emp_cells = np.bincount(sub['idx'].to_numpy(), minlength=4) / len(sub)
        ind_mean = [float(sub['p11_ind'].mean()),
                    float((sub['p_a'] * (1 - sub['p_b'])).mean()),
                    float(((1 - sub['p_a']) * sub['p_b']).mean()),
                    float(((1 - sub['p_a']) * (1 - sub['p_b'])).mean())]
        cop_mean = [float(sub['p11_cop'].mean()),
                    float((sub['p_a'] - sub['p11_cop']).mean()),
                    float((sub['p_b'] - sub['p11_cop']).mean()),
                    float((1 - sub['p_a'] - sub['p_b'] + sub['p11_cop']).mean())]
        descriptive[sport] = dict(
            primary=looks[sport],
            delta_logloss=e_ll,
            both_over_brier=e_both,
            vs_train_empirical_cells=e_emp,
            game_equal_sensitivity=dict(brier=e_ge_b, logloss=e_ge_ll),
            by_relationship=by_rel,
            by_fold=by_fold,
            per_rel_market_fold=per_cell,
            per_rel_market=per_rel_mkt,
            empirical_cell_freq=[float(x) for x in emp_cells],
            indep_implied_cell_mean=ind_mean,
            copula_implied_cell_mean=cop_mean,
        )

    # all-sports pooled (descriptive, cluster by sport+gid)
    all_long = pd.concat([data[s]['test_long'] for s in ['nba', 'nhl', 'nfl']],
                         ignore_index=True)
    all_long['cluster'] = all_long['sport'] + '|' + all_long['gid']
    e_all_b = cluster_boot_mean_diff(all_long['d_brier'].to_numpy(),
                                     all_long['cluster'].to_numpy())
    e_all_ll = cluster_boot_mean_diff(all_long['d_ll'].to_numpy(),
                                      all_long['cluster'].to_numpy())
    all_pooled = dict(
        n=int(len(all_long)), n_games=int(all_long['gid'].nunique()),
        n_sport_games=int(all_long['cluster'].nunique()),
        delta_brier=e_all_b, delta_logloss=e_all_ll,
        brier_copula=float(all_long['brier_cop'].mean()),
        brier_indep=float(all_long['brier_ind'].mean()),
    )
    # pooled by relationship (descriptive)
    pooled_rel = {}
    for rel, g in all_long.groupby('relationship', sort=True):
        eg = cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['cluster'].to_numpy())
        pooled_rel[str(rel)] = dict(
            n=int(len(g)), n_games=int(g['gid'].nunique()),
            delta_brier=eg['effect'], delta_brier_ci=eg['ci'],
            p_norm=eg['p_norm'],
        )

    rho_table = {s: data[s]['rho_rows'] for s in ['nba', 'nhl', 'nfl']}
    counts = {s: dict(total_pairs=int(len(data[s]['pairs_df'])),
                      test_rows=int(len(data[s]['test_long'])),
                      test_games=int(data[s]['test_long']['gid'].nunique())) for s in ['nba', 'nhl', 'nfl']}

    result = dict(
        round=543, generated_seed=SEED, bootstrap_draws=B, sample_id=SAMPLE_ID,
        counts=counts,
        looks={name: dict(n=m['n'], n_games=m['n_games'],
                          delta_brier=m['delta_brier'],
                          delta_brier_ci=m['delta_brier_ci'],
                          boot_sd=m['boot_sd'], p_norm=m['p_norm'],
                          holm_p=m['holm_p'],
                          delta_logloss=m['delta_logloss'],
                          delta_logloss_ci=m['delta_logloss_ci'],
                          brier_copula=m['brier_copula'],
                          brier_indep=m['brier_indep'],
                          ll_copula=m['ll_copula'], ll_indep=m['ll_indep'],
                          hit_joint=m['hit_joint'])
                 for (name, m) in names},
        folds={s: data[s]['fold_meta'] for s in ['nba', 'nhl', 'nfl']},
        rho_fits=rho_table,
        descriptive=descriptive,
        all_sports_pooled=all_pooled,
        pooled_by_relationship=pooled_rel,
        checks=checks,
        looks_registered=look_rows,
        real_kalshi_comparisons=0, held_out_oos=0, promotions=0,
    )
    with open(OUT / 'result.json', 'w') as f:
        json.dump(result, f, indent=2)
    print('wrote result.json', flush=True)
    print('all_sports_pooled:', json.dumps(all_pooled), flush=True)


if __name__ == '__main__':
    main()
