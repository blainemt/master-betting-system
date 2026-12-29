"""Round 541: full-season multi-season walk-forward BIVARIATE GAUSSIAN COPULA
cross-market decomposition on same-player same-game prop pairs from the NBA,
NHL and NFL closing-line panels (bookmaker-close no-vig proxy).

Challenger: bivariate Gaussian copula (bivariate probit) anchored at each
market's closing main-line probability, with latent correlation rho fitted by
training-only MLE on the 2x2 over/under joint cells.
Baseline: independence product of the same closing marginals.

Read-only inputs. Writes result.json under round_541 and registers 3 looks in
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

SEED = 20261241
B = 2000
SAMPLE_ID = 'cross_market_copula_joint_fs_wf_2023_2026'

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


def bvnorm_cdf(h, k, rho):
    """Phi_2(h, k; rho) via Gauss-Legendre on the Plackett integral."""
    h = np.asarray(h, dtype=float)
    k = np.asarray(k, dtype=float)
    base = ndtr(h) * ndtr(k)
    if rho == 0.0:
        return base
    t = 0.5 * rho * (GL_X + 1.0)               # nodes over [0, rho]
    w = 0.5 * rho * GL_W
    denom = 1.0 - t ** 2
    # integrand for each row/node
    exponent = -(h[:, None] ** 2 - 2.0 * h[:, None] * k[:, None] * t[None, :]
                 + k[:, None] ** 2) / (2.0 * denom[None, :])
    f = np.exp(exponent) / (2.0 * np.pi * np.sqrt(denom)[None, :])
    integral = (f * w[None, :]).sum(axis=1)
    return base + integral


def copula_cells(p_a, p_b, rho):
    """Return 4-cell joint probabilities for Gaussian copula anchored at marginals."""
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
    """Training-only MLE of Gaussian copula correlation rho."""
    idx = cell_index(y_a, y_b)
    onehot = np.eye(4)[idx]

    def neg_ll(rho):
        cells = copula_cells(p_a, p_b, rho)
        prob = cells[np.arange(len(idx)), idx]
        ll = np.log(np.clip(prob, 1e-12, 1.0))
        return -float(np.sum(ll))

    opt = minimize_scalar(neg_ll, bounds=(-0.95, 0.95), method='bounded',
                          options={'xatol': 1e-5})
    return float(opt.x), float(-opt.fun), int(len(idx))


def joint_scores(cells, idx):
    onehot = np.eye(4)[idx]
    brier = np.sum((cells - onehot) ** 2, axis=1)
    ll = -np.log(np.clip(cells[np.arange(len(idx)), idx], 1e-6, 1 - 1e-6))
    return brier, ll


def build_sport_pairs(sport):
    """Return long table of same-player same-game market pairs with market marginals."""
    rows = []
    if sport == 'nba':
        df = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nba_base.parquet',
                             columns=['gid', 'pid', 'season', 'market', 'line',
                                      'nv_over', 'actual', 'over'])
        df['gid'] = df['gid'].astype(str)
        df['pid'] = df['pid'].astype(str)
        pcol = 'nv_over'
        pairs = [('player_points', 'player_rebounds', 'PTSxREB'),
                 ('player_points', 'player_assists', 'PTSxAST'),
                 ('player_rebounds', 'player_assists', 'REBxAST')]
        seasons = ['2023-24', '2024-25', '2025-26']
    elif sport == 'nhl':
        df = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' /
                             'fs_nhl_contracts_features.parquet',
                             columns=['gid', 'pid', 'season', 'market', 'line',
                                      'modal', 'market_p', 'actual', 'y'])
        df = df[df['modal'] == True].copy()
        df['gid'] = df['gid'].astype(str)
        df['pid'] = df['pid'].astype(str)
        pcol = 'market_p'
        pairs = [('player_points', 'player_shots_on_goal', 'PTSxSOG')]
        seasons = ['2023-24', '2024-25', '2025-26', '2026-27']
    elif sport == 'nfl':
        df = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' /
                             'fs_nfl_contracts_features.parquet',
                             columns=['gid', 'pid', 'season', 'market', 'line',
                                      'modal', 'market_p', 'actual', 'y'])
        df = df[df['modal'] == True].copy()
        df['gid'] = df['gid'].astype(str)
        df['pid'] = df['pid'].astype(str)
        df['season'] = df['season'].astype(int)
        pcol = 'market_p'
        pairs = [('player_receptions', 'player_reception_yds', 'RECxRECYDS'),
                 ('player_receptions', 'player_rush_yds', 'RECxRUSHYDS'),
                 ('player_reception_yds', 'player_rush_yds', 'RECYDSxRUSHYDS')]
        seasons = [2023, 2024, 2025]
    else:
        raise ValueError(sport)

    df = df.dropna(subset=['line', 'actual', pcol])
    df = df[(df[pcol] > 0) & (df[pcol] < 1)]
    df = df.drop_duplicates(['gid', 'pid', 'market'])
    base_cols = ['gid', 'pid', 'season', pcol, 'line', 'actual']
    out = []
    for a, b, label in pairs:
        da = df[df['market'] == a][base_cols].rename(
            columns={pcol: 'p_a', 'line': 'line_a', 'actual': 'actual_a'})
        db = df[df['market'] == b][base_cols].rename(
            columns={pcol: 'p_b', 'line': 'line_b', 'actual': 'actual_b'})
        m = da.merge(db, on=['gid', 'pid', 'season'], how='inner')
        m['pair'] = label
        m['sport'] = sport
        m['y_a'] = (m['actual_a'] > m['line_a']).astype(int)
        m['y_b'] = (m['actual_b'] > m['line_b']).astype(int)
        out.append(m.drop(columns=['actual_a', 'actual_b', 'line_a', 'line_b']))
    res = pd.concat(out, ignore_index=True)
    return res, seasons


FOLDS = {
    'nba': [(1, '2024-25', ['2023-24']),
            (2, '2025-26', ['2023-24', '2024-25'])],
    'nhl': [(1, '2024-25', ['2023-24']),
            (2, '2025-26', ['2023-24', '2024-25']),
            (3, '2026-27', ['2023-24', '2024-25', '2025-26'])],
    'nfl': [(1, 2024, [2023]),
            (2, 2025, [2023, 2024])],
}

PRIMARY_PAIRS = {
    'nba': ['PTSxREB', 'PTSxAST', 'REBxAST'],
    'nhl': ['PTSxSOG'],
    'nfl': ['RECxRECYDS'],
}


def score_sport(sport):
    pairs_df, seasons = build_sport_pairs(sport)
    folds = FOLDS[sport]
    fold_meta = []
    rho_rows = []
    test_frames = []

    for fold_id, test_season, train_seasons in folds:
        pair_label = None
        for pair in PRIMARY_PAIRS[sport] + [p for p in pairs_df['pair'].unique()
                                            if p not in PRIMARY_PAIRS[sport]]:
            sub = pairs_df[pairs_df['pair'] == pair]
            train = sub[sub['season'].isin(train_seasons)]
            test = sub[sub['season'] == test_season].copy()
            if len(train) == 0 or len(test) == 0:
                continue
            assert len(set(train['gid']) & set(test['gid'])) == 0
            rho, ll, n_train = fit_rho(train['p_a'].to_numpy(), train['p_b'].to_numpy(),
                                       train['y_a'].to_numpy(), train['y_b'].to_numpy())
            rho_rows.append(dict(sport=sport, pair=pair, fold=fold_id, rho=rho,
                                 train_ll=ll, n_train=int(n_train),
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
            # both-over event (descriptive)
            y_both = (y_a * y_b).astype(float)
            both_brier_cop = (cells_cop[:, 0] - y_both) ** 2
            both_brier_ind = (cells_ind[:, 0] - y_both) ** 2
            # training empirical cells baseline (descriptive)
            train_idx = cell_index(train['y_a'].to_numpy(), train['y_b'].to_numpy())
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
            test_frames.append(test)
        fold_meta.append(dict(fold=fold_id, test_season=str(test_season),
                              train_seasons=[str(s) for s in train_seasons]))

    test_long = pd.concat(test_frames, ignore_index=True)
    return pairs_df, test_long, rho_rows, fold_meta


def metrics_for(sub, dcol, llcol):
    e = cluster_boot_mean_diff(sub[dcol].to_numpy(), sub['gid'].to_numpy())
    e_ll = cluster_boot_mean_diff(sub[llcol].to_numpy(), sub['gid'].to_numpy())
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
        print(f'{sport}: pairs={len(pairs_df)} test_rows={len(test_long)} '
              f'games={test_long["gid"].nunique()} '
              f'rhos={[(r["pair"], r["fold"], round(r["rho"],4)) for r in rho_rows]}',
              flush=True)

    # ---- registered looks (3): pooled joint Brier per sport on primary pairs
    looks = {}
    for sport in ['nba', 'nhl', 'nfl']:
        sub = data[sport]['test_long']
        sub = sub[sub['pair'].isin(PRIMARY_PAIRS[sport])]
        m = metrics_for(sub, 'd_brier', 'd_ll')
        m['n_primary_pairs'] = len(PRIMARY_PAIRS[sport])
        looks[sport] = m

    names = [
        ('nba_pairs_joint_brier_copula_minus_indep', looks['nba']),
        ('nhl_points_sog_joint_brier_copula_minus_indep', looks['nhl']),
        ('nfl_rec_recyds_joint_brier_copula_minus_indep', looks['nfl']),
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
        row = look_ledger.register_look(SAMPLE_ID, '541', name,
                                        float(m['delta_brier']), tuple(ci), int(m['n']))
        look_rows.append(row)
        print(f"look {name}: n={m['n']} dBrier={m['delta_brier']:+.6f} "
              f"CI=[{m['delta_brier_ci'][0]:+.6f},{m['delta_brier_ci'][1]:+.6f}] "
              f"p={m['p_norm']:.3g} Holm={q:.3g}", flush=True)

    # ---- descriptive breakdowns
    descriptive = {}
    for sport in ['nba', 'nhl', 'nfl']:
        sub_all = data[sport]['test_long']
        sub = sub_all[sub_all['pair'].isin(PRIMARY_PAIRS[sport])]
        # joint log-loss primary
        e_ll = cluster_boot_mean_diff(sub['d_ll'].to_numpy(), sub['gid'].to_numpy())
        # both-over brier
        e_both = cluster_boot_mean_diff(sub['d_both_brier'].to_numpy(), sub['gid'].to_numpy())
        # vs training empirical cells
        e_emp = cluster_boot_mean_diff(sub['d_emp_brier'].to_numpy(), sub['gid'].to_numpy())
        # per pair x fold
        per_pair_fold = {}
        for (pair, fold), g in sub.groupby(['pair', 'fold'], sort=True):
            eg = cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['gid'].to_numpy())
            per_pair_fold[f'{pair}|fold{fold}'] = dict(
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
        # test cell frequency vs indep implied (primary)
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
            per_pair_fold=per_pair_fold,
            empirical_cell_freq=[float(x) for x in emp_cells],
            indep_implied_cell_mean=ind_mean,
            copula_implied_cell_mean=cop_mean,
        )

    # all-sports pooled (descriptive, cluster by sport+gid)
    all_long = pd.concat([data[s]['test_long'] for s in ['nba', 'nhl', 'nfl']], ignore_index=True)
    all_prim = all_long[all_long.apply(
        lambda r: r['pair'] in PRIMARY_PAIRS[r['sport']], axis=1)].copy()
    all_prim['cluster'] = all_prim['sport'] + '|' + all_prim['gid']
    e_all_b = cluster_boot_mean_diff(all_prim['d_brier'].to_numpy(), all_prim['cluster'].to_numpy())
    e_all_ll = cluster_boot_mean_diff(all_prim['d_ll'].to_numpy(), all_prim['cluster'].to_numpy())
    all_pooled = dict(
        n=int(len(all_prim)), n_games=int(all_prim['gid'].nunique()),
        n_sport_games=int(all_prim['cluster'].nunique()),
        delta_brier=e_all_b, delta_logloss=e_all_ll,
        brier_copula=float(all_prim['brier_cop'].mean()),
        brier_indep=float(all_prim['brier_ind'].mean()),
    )

    # additional NFL pairs descriptive
    nfl_long = data['nfl']['test_long']
    extra_nfl = {}
    for pair in ['RECxRUSHYDS', 'RECYDSxRUSHYDS']:
        g = nfl_long[nfl_long['pair'] == pair]
        if len(g) == 0:
            continue
        eg = cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['gid'].to_numpy())
        extra_nfl[pair] = dict(
            n=int(len(g)), n_games=int(g['gid'].nunique()),
            delta_brier=eg['effect'], delta_brier_ci=eg['ci'], p_norm=eg['p_norm'],
            rho_by_fold={str(f): float(x) for f, x in
                         g.groupby('fold')['rho'].first().items()},
        )

    # rho stability and per-sport pair counts
    rho_table = {}
    for sport in ['nba', 'nhl', 'nfl']:
        rho_table[sport] = data[sport]['rho_rows']

    result = dict(
        round=541, generated_seed=SEED, bootstrap_draws=B, sample_id=SAMPLE_ID,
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
        extra_nfl_pairs=extra_nfl,
        checks=checks,
        looks_registered=look_rows,
        real_kalshi_comparisons=0, held_out_oos=0, promotions=0,
    )
    with open(OUT / 'result.json', 'w') as f:
        json.dump(result, f, indent=2)
    print('wrote result.json', flush=True)
    print('all_sports_pooled:', json.dumps({k: v for k, v in all_pooled.items()}),
          flush=True)


if __name__ == '__main__':
    main()
