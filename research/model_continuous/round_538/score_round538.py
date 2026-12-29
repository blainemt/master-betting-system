"""Round 538: full-season multi-season walk-forward DISCRETE COUNT decomposition
on the NHL player-props panel (fs_nhl_contracts_features.parquet; bookmaker-close
no-vig proxy), scored on the panel's ALT-LINE rungs.

Challenger: Negative Binomial count distribution per market anchored to the
closing main-line no-vig over probability (market_p at the modal line),
dispersion shape r_m by maximum likelihood of realized counts on the training
seasons' main-line rows only.
Baselines at alt-line rungs: a Poisson shape anchored at the same main line,
and the closing bookmaker alt-line price (market_p on the alt row).

Read-only inputs. Writes result.json under round_538 and registers 3 looks in
LOOK_LEDGER.jsonl. No real Kalshi ask is used.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as _stats
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research' / 'model_continuous'))
import look_ledger  # noqa: E402

SEED = 20261238
B = 2000
SAMPLE_ID = 'nhl_count_decomp_altline_fs_wf_2023_2027'
FOLDS = [
    (1, '2024-25', ['2023-24']),
    (2, '2025-26', ['2023-24', '2024-25']),
    (3, '2026-27', ['2023-24', '2024-25', '2025-26']),
]
MARKETS = ['player_points', 'player_shots_on_goal']
COLS = ['event_id', 'pid', 'player', 'market', 'line', 'modal',
        'market_p', 'y', 'actual', 'season', 'gid']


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
    return dict(effect=est, ci=[float(lo), float(hi)], boot_sd=sd,
                p_norm=p_norm, n_games=int(G))


def nb_anchor_mu(line, p_over, r, iters=80):
    """Solve NB mean mu so that P(X > line) = p_over for half-integer line."""
    line = np.asarray(line, dtype=float)
    p_over = np.clip(np.asarray(p_over, dtype=float), 1e-8, 1 - 1e-8)
    k = np.floor(line).astype(int)  # P(X > line) = P(X > floor(line)) = sf(k)
    lo = np.full(len(line), np.log(1e-4))
    hi = np.full(len(line), np.log(np.maximum(300.0, 2.0 * line + 300.0)))
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        mu = np.exp(mid)
        p_nb = r / (r + mu)
        sf = nbinom.sf(k, r, p_nb)
        take_hi = sf >= p_over
        hi = np.where(take_hi, mid, hi)
        lo = np.where(take_hi, lo, mid)
    return np.exp(0.5 * (lo + hi))


def poisson_anchor_lam(line, p_over, iters=80):
    """Solve Poisson mean lam so that P(X > line) = p_over for half-integer line."""
    line = np.asarray(line, dtype=float)
    p_over = np.clip(np.asarray(p_over, dtype=float), 1e-8, 1 - 1e-8)
    k = np.floor(line).astype(int)
    lo = np.full(len(line), np.log(1e-4))
    hi = np.full(len(line), np.log(np.maximum(300.0, 2.0 * line + 300.0)))
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        lam = np.exp(mid)
        sf = poisson.sf(k, lam)
        take_hi = sf >= p_over
        hi = np.where(take_hi, mid, hi)
        lo = np.where(take_hi, lo, mid)
    return np.exp(0.5 * (lo + hi))


def fit_r_market(train_main, market):
    """MLE of NB shape r on training MAIN-LINE rows only (mean anchored to market_p)."""
    sub = train_main[train_main['market'] == market]
    line = sub['line'].to_numpy(dtype=float)
    p = sub['market_p'].to_numpy(dtype=float)
    actual = sub['actual'].to_numpy(dtype=float)
    assert np.all(np.isfinite(actual)) and np.all(actual == np.floor(actual))

    def neg_ll(log_r):
        r = float(np.exp(log_r))
        mu = nb_anchor_mu(line, p, r)
        p_nb = r / (r + mu)
        ll = nbinom.logpmf(actual, r, p_nb)
        # clip any non-finite logpmf to a fixed finite floor (constant across r
        # for the same rows) so the summed likelihood stays differentiable.
        ll = np.where(np.isfinite(ll), ll, -700.0)
        return -float(np.sum(ll))

    opt = minimize_scalar(neg_ll, bounds=(np.log(0.25), np.log(500.0)),
                          method='bounded', options={'xatol': 1e-5})
    r_hat = float(np.exp(opt.x))
    return r_hat, float(-opt.fun), int(len(sub))


def build_alt_table(df, main_lookup, r_by_market, fold_label):
    """Alt rows (modal==False) of one test fold with anchor + predictions."""
    alt = df[~df['modal']].copy()
    alt = alt.merge(main_lookup, on=['event_id', 'pid', 'market'], how='left')
    # attach fitted r and anchored NB/Poisson predictions per market
    alt['r'] = alt['market'].map(r_by_market)
    mu = np.empty(len(alt), dtype=float)
    lam = np.empty(len(alt), dtype=float)
    for m in MARKETS:
        sel = (alt['market'].to_numpy() == m)
        if sel.any():
            ml = alt.loc[sel, 'modal_line'].to_numpy(dtype=float)
            mp = alt.loc[sel, 'main_p'].to_numpy(dtype=float)
            mu[sel] = nb_anchor_mu(ml, mp, r_by_market[m])
            lam[sel] = poisson_anchor_lam(ml, mp)
    alt['mu'] = mu
    alt['lam'] = lam
    k_alt = np.floor(alt['line'].to_numpy(dtype=float)).astype(int)
    p_nb = np.empty(len(alt), dtype=float)
    p_po = np.empty(len(alt), dtype=float)
    for m in MARKETS:
        sel = (alt['market'].to_numpy() == m)
        if not sel.any():
            continue
        r = r_by_market[m]
        p_nb[sel] = 1.0 - nbinom.cdf(k_alt[sel], r, r / (r + mu[sel]))
        p_po[sel] = 1.0 - poisson.cdf(k_alt[sel], lam[sel])
    alt['p_nb'] = np.clip(p_nb, 1e-6, 1 - 1e-6)
    alt['p_pois'] = np.clip(p_po, 1e-6, 1 - 1e-6)
    alt['p_mkt'] = np.clip(alt['market_p'].to_numpy(dtype=float), 1e-6, 1 - 1e-6)
    alt['alt_dir'] = np.where(alt['line'].to_numpy() > alt['modal_line'].to_numpy(),
                              'above_main', 'below_main')
    alt['fold'] = fold_label
    alt['y'] = alt['y'].astype(float)
    return alt


def brier(p, y):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def main():
    cap = look_ledger.check_planned_looks({SAMPLE_ID: 3})
    print('look capacity:', json.dumps(cap), flush=True)

    raw = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' /
                          'fs_nhl_contracts_features.parquet', columns=COLS)
    raw['gid'] = raw['gid'].astype(str)
    raw['event_id'] = raw['event_id'].astype(str)
    print('panel rows', len(raw), 'games', raw['gid'].nunique(),
          'seasons', raw['season'].value_counts().sort_index().to_dict(),
          'markets', raw['market'].value_counts().to_dict(), flush=True)

    # data checks
    checks = {}
    checks['y_match'] = float((raw['y'] == (raw['actual'] > raw['line']).astype(int)).mean())
    checks['null_actual'] = int(raw['actual'].isna().sum())
    checks['null_market_p'] = int(raw['market_p'].isna().sum())
    checks['null_line'] = int(raw['line'].isna().sum())
    checks['integer_lines'] = int((raw['line'] % 1 == 0).sum())
    main = raw[raw['modal']]
    checks['integer_main_lines'] = int((main['line'] % 1 == 0).sum())
    checks['main_rows'] = int(len(main))
    checks['main_dup_key'] = int(main.duplicated(['event_id', 'pid', 'market']).sum())
    main_lookup = main[['event_id', 'pid', 'market', 'line', 'market_p']].rename(
        columns={'line': 'modal_line', 'market_p': 'main_p'})
    alt_check = raw[~raw['modal']].merge(main_lookup, on=['event_id', 'pid', 'market'],
                                         how='left')
    checks['alt_rows'] = int(len(raw[~raw['modal']]))
    checks['alt_missing_main_p'] = int(alt_check['main_p'].isna().sum())
    checks['alt_missing_main_line'] = int(alt_check['modal_line'].isna().sum())
    assert checks['y_match'] == 1.0 and checks['null_actual'] == 0
    assert checks['null_market_p'] == 0 and checks['null_line'] == 0
    assert checks['integer_lines'] == 0 and checks['integer_main_lines'] == 0
    assert checks['main_dup_key'] == 0
    assert checks['alt_missing_main_p'] == 0 and checks['alt_missing_main_line'] == 0

    # folds
    fold_gids = {}
    r_rows = []
    long_parts = []
    fold_meta = []
    for fid, test_season, train_seasons in FOLDS:
        train = raw[raw['season'].isin(train_seasons)]
        test = raw[raw['season'] == test_season]
        train_main = train[train['modal']]
        tg = set(train['gid'].unique())
        eg = set(test['gid'].unique())
        assert len(tg & eg) == 0, 'gid overlap train/test'
        fold_gids[fid] = eg
        r_by_market = {}
        for m in MARKETS:
            r_hat, ll_hat, n_train = fit_r_market(train_main, m)
            r_by_market[m] = r_hat
            r_rows.append(dict(fold=fid, market=m, r=r_hat, train_ll=ll_hat,
                               n_train=n_train))
            print(f'fold {fid} {m}: r={r_hat:.4f} train LL={ll_hat:.2f} '
                  f'n_train={n_train}', flush=True)
        alt = build_alt_table(test, main_lookup, r_by_market, fid)
        long_parts.append(alt)
        # anchor sanity on test main-line rows
        anchor_err = []
        for m in MARKETS:
            sub = test[(test['market'] == m) & (test['modal'])]
            if len(sub) == 0:
                continue
            mu = nb_anchor_mu(sub['line'].to_numpy(dtype=float),
                              sub['market_p'].to_numpy(dtype=float), r_by_market[m])
            r = r_by_market[m]
            sf = nbinom.sf(np.floor(sub['line'].to_numpy(dtype=float)).astype(int),
                           r, r / (r + mu))
            anchor_err.append(float(np.max(np.abs(sf - sub['market_p'].to_numpy()))))
        fold_meta.append(dict(
            fold=fid, test_season=test_season, train_seasons=train_seasons,
            n_train_rows=int(len(train)), n_test_rows=int(len(test)),
            n_games_train=int(len(tg)), n_games_test=int(len(eg)),
            n_alt_scored=int(len(alt)),
            anchor_max_abs_err=float(max(anchor_err)) if anchor_err else None,
            r_by_market=r_by_market,
        ))
    long = pd.concat(long_parts, ignore_index=True)
    assert len(fold_gids[1] & fold_gids[2]) == 0, 'test fold gid overlap'
    assert len(fold_gids[1] & fold_gids[3]) == 0, 'test fold gid overlap'
    assert len(fold_gids[2] & fold_gids[3]) == 0, 'test fold gid overlap'
    print('alt observations scored:', len(long), 'games', long['gid'].nunique(), flush=True)
    print('anchor max err per fold', [m['anchor_max_abs_err'] for m in fold_meta])

    y = long['y'].to_numpy(dtype=float)
    d_pois = (long['p_nb'].to_numpy() - y) ** 2 - (long['p_pois'].to_numpy() - y) ** 2
    d_mkt = (long['p_nb'].to_numpy() - y) ** 2 - (long['p_mkt'].to_numpy() - y) ** 2
    ll_d_pois = (-(y * np.log(long['p_nb']) + (1 - y) * np.log(1 - long['p_nb']))) - \
                (-(y * np.log(long['p_pois']) + (1 - y) * np.log(1 - long['p_pois'])))
    ll_d_mkt = (-(y * np.log(long['p_nb']) + (1 - y) * np.log(1 - long['p_nb']))) - \
               (-(y * np.log(long['p_mkt']) + (1 - y) * np.log(1 - long['p_mkt'])))
    long['d_pois'] = d_pois
    long['d_mkt'] = d_mkt
    long['ll_d_pois'] = ll_d_pois
    long['ll_d_mkt'] = ll_d_mkt

    def slice_metrics(mask, dcol, llcol, basecol):
        sub = long.loc[mask]
        e = cluster_boot_mean_diff(sub[dcol].to_numpy(), sub['gid'].to_numpy())
        e_ll = cluster_boot_mean_diff(sub[llcol].to_numpy(), sub['gid'].to_numpy())
        return dict(
            n=int(mask.sum()), n_games=int(sub['gid'].nunique()),
            delta_brier=e['effect'], delta_brier_ci=e['ci'],
            boot_sd=e['boot_sd'], p_norm=e['p_norm'],
            delta_logloss=e_ll['effect'], delta_logloss_ci=e_ll['ci'],
            brier_nb=brier(sub['p_nb'].to_numpy(), sub['y'].to_numpy()),
            brier_base=brier(sub[basecol].to_numpy(), sub['y'].to_numpy()),
            ll_nb=logloss(sub['p_nb'].to_numpy(), sub['y'].to_numpy()),
            ll_base=logloss(sub[basecol].to_numpy(), sub['y'].to_numpy()),
            mean_nb=float(sub['p_nb'].mean()),
            mean_base=float(sub[basecol].mean()),
            hit=float(sub['y'].mean()),
        )

    all_mask = np.ones(len(long), dtype=bool)
    sog_mask = (long['market'].to_numpy() == 'player_shots_on_goal')
    looks = {}
    looks['nb_vs_poisson_all_alt_dBrier'] = slice_metrics(
        all_mask, 'd_pois', 'll_d_pois', 'p_pois')
    looks['nb_vs_market_all_alt_dBrier'] = slice_metrics(
        all_mask, 'd_mkt', 'll_d_mkt', 'p_mkt')
    looks['nb_vs_market_sog_dBrier'] = slice_metrics(
        sog_mask, 'd_mkt', 'll_d_mkt', 'p_mkt')

    pvals = [looks[k]['p_norm'] for k in looks]
    adj = holm(pvals)
    look_rows = []
    for (name, d), q in zip(looks.items(), adj):
        d['holm_p'] = float(q)
        ci = (d['delta_brier_ci'][0], d['delta_brier_ci'][1])
        if not (ci[0] < d['delta_brier'] < ci[1]):
            ci = (d['delta_brier'] - 1.96 * abs(d['delta_brier'] - ci[0]),
                  d['delta_brier'] + 1.96 * abs(ci[1] - d['delta_brier']))
        row = look_ledger.register_look(SAMPLE_ID, '538', name,
                                        float(d['delta_brier']), tuple(ci), int(d['n']))
        look_rows.append(row)
        print(f"look {name}: n={d['n']} dBrier={d['delta_brier']:+.6f} "
              f"CI=[{d['delta_brier_ci'][0]:+.6f},{d['delta_brier_ci'][1]:+.6f}] "
              f"p={d['p_norm']:.3g} Holm={q:.3g}", flush=True)

    # descriptors: per market x fold
    by_market_fold = {}
    for (m, f), sub in long.groupby(['market', 'fold'], sort=True):
        ep = cluster_boot_mean_diff(sub['d_pois'].to_numpy(), sub['gid'].to_numpy())
        em = cluster_boot_mean_diff(sub['d_mkt'].to_numpy(), sub['gid'].to_numpy())
        by_market_fold[f'{m}|fold{f}'] = dict(
            n=int(len(sub)), n_games=int(sub['gid'].nunique()),
            dBrier_vs_poisson=ep['effect'], dBrier_vs_poisson_ci=ep['ci'],
            dBrier_vs_market=em['effect'], dBrier_vs_market_ci=em['ci'],
            p_vs_market=em['p_norm'],
            brier_nb=brier(sub['p_nb'].to_numpy(), sub['y'].to_numpy()),
            brier_poisson=brier(sub['p_pois'].to_numpy(), sub['y'].to_numpy()),
            brier_market=brier(sub['p_mkt'].to_numpy(), sub['y'].to_numpy()),
            hit=float(sub['y'].mean()),
            mean_nb=float(sub['p_nb'].mean()),
            mean_poisson=float(sub['p_pois'].mean()),
            mean_market=float(sub['p_mkt'].mean()),
        )

    # descriptors: per alt direction relative to main line
    by_alt_dir = {}
    for ad, sub in long.groupby('alt_dir', sort=True):
        ep = cluster_boot_mean_diff(sub['d_pois'].to_numpy(), sub['gid'].to_numpy())
        em = cluster_boot_mean_diff(sub['d_mkt'].to_numpy(), sub['gid'].to_numpy())
        by_alt_dir[ad] = dict(
            n=int(len(sub)), n_games=int(sub['gid'].nunique()),
            dBrier_vs_poisson=ep['effect'], dBrier_vs_poisson_ci=ep['ci'],
            dBrier_vs_market=em['effect'], dBrier_vs_market_ci=em['ci'],
            p_vs_market=em['p_norm'],
            hit=float(sub['y'].mean()),
            mean_nb=float(sub['p_nb'].mean()),
            mean_poisson=float(sub['p_pois'].mean()),
            mean_market=float(sub['p_mkt'].mean()),
        )

    # descriptors: per alt-line distance from main line
    long['dist'] = (long['line'] - long['modal_line']).abs()
    by_dist = {}
    for dd, sub in long.groupby('dist', sort=True):
        if len(sub) < 50:
            continue
        em = cluster_boot_mean_diff(sub['d_mkt'].to_numpy(), sub['gid'].to_numpy())
        by_dist[f'{dd:.1f}'] = dict(
            n=int(len(sub)), n_games=int(sub['gid'].nunique()),
            dBrier_vs_market=em['effect'], dBrier_vs_market_ci=em['ci'],
            p_vs_market=em['p_norm'], hit=float(sub['y'].mean()),
            mean_nb=float(sub['p_nb'].mean()),
            mean_market=float(sub['p_mkt'].mean()),
        )

    # calibration bands by NB predicted prob
    bands = [(0.0, 0.20), (0.20, 0.35), (0.35, 0.50), (0.50, 0.65),
             (0.65, 0.80), (0.80, 1.01)]
    cal_bands = {}
    for lo, hi in bands:
        m = (long['p_nb'].to_numpy() >= lo) & (long['p_nb'].to_numpy() < hi)
        if m.sum() == 0:
            continue
        sub = long.loc[m]
        cal_bands[f'{lo:.2f}_{hi:.2f}'] = dict(
            n=int(m.sum()), hit=float(sub['y'].mean()),
            mean_nb=float(sub['p_nb'].mean()),
            mean_poisson=float(sub['p_pois'].mean()),
            mean_market=float(sub['p_mkt'].mean()),
        )

    # row-equal-weight sensitivity: average predictions over alt rows within (gid, pid, market, fold)
    rg = long.groupby(['gid', 'pid', 'market', 'fold'], sort=False)
    eq = rg.agg(y=('y', 'mean'), p_nb=('p_nb', 'mean'),
                p_pois=('p_pois', 'mean'), p_mkt=('p_mkt', 'mean')).reset_index()
    d_eq_pois = (eq['p_nb'] - eq['y']) ** 2 - (eq['p_pois'] - eq['y']) ** 2
    e_eq_pois = cluster_boot_mean_diff(d_eq_pois.to_numpy(), eq['gid'].to_numpy())
    d_eq_mkt = (eq['p_nb'] - eq['y']) ** 2 - (eq['p_mkt'] - eq['y']) ** 2
    e_eq_mkt = cluster_boot_mean_diff(d_eq_mkt.to_numpy(), eq['gid'].to_numpy())
    row_equal = dict(
        n_player_games=int(len(eq)), n_games=int(eq['gid'].nunique()),
        delta_brier_vs_poisson=e_eq_pois['effect'], ci_poisson=e_eq_pois['ci'],
        p_poisson=e_eq_pois['p_norm'],
        delta_brier_vs_market=e_eq_mkt['effect'], ci_market=e_eq_mkt['ci'],
        p_market=e_eq_mkt['p_norm'],
    )

    # market vs poisson descriptive
    d_pm = (long['p_pois'].to_numpy() - y) ** 2 - (long['p_mkt'].to_numpy() - y) ** 2
    e_pm = cluster_boot_mean_diff(d_pm, long['gid'].to_numpy())
    poisson_vs_market = dict(effect=e_pm['effect'], ci=e_pm['ci'], p_norm=e_pm['p_norm'])

    result = dict(
        round=538, generated_seed=SEED, bootstrap_draws=B, sample_id=SAMPLE_ID,
        panel=dict(rows=int(len(raw)), games=int(raw['gid'].nunique()),
                   seasons=raw['season'].value_counts().sort_index().to_dict(),
                   markets=raw['market'].value_counts().to_dict()),
        checks=checks, folds=fold_meta, r_fits=r_rows,
        alt_n_scored=int(len(long)),
        looks={k: {'n': v['n'], 'n_games': v['n_games'],
                   'delta_brier': v['delta_brier'],
                   'delta_brier_ci': v['delta_brier_ci'],
                   'boot_sd': v['boot_sd'], 'p_norm': v['p_norm'],
                   'holm_p': v['holm_p'],
                   'delta_logloss': v['delta_logloss'],
                   'delta_logloss_ci': v['delta_logloss_ci'],
                   'brier_nb': v['brier_nb'], 'brier_base': v['brier_base'],
                   'll_nb': v['ll_nb'], 'll_base': v['ll_base'],
                   'mean_nb': v['mean_nb'], 'mean_base': v['mean_base'],
                   'hit': v['hit']}
               for k, v in looks.items()},
        by_market_fold=by_market_fold, by_alt_dir=by_alt_dir,
        by_dist=by_dist, cal_bands=cal_bands,
        row_equal_weight=row_equal,
        poisson_vs_market_descriptive=poisson_vs_market,
        looks_registered=look_rows,
        real_kalshi_comparisons=0, held_out_oos=0, promotions=0,
    )
    with open(OUT / 'result.json', 'w') as f:
        json.dump(result, f, indent=2)
    print('wrote result.json; r_fits:', json.dumps(r_rows), flush=True)
    print('row_equal:', json.dumps(row_equal), flush=True)
    print('poisson_vs_market:', json.dumps(poisson_vs_market), flush=True)


if __name__ == '__main__':
    main()
