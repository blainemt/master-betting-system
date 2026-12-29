"""Round 536: full-season multi-season walk-forward DISCRETE COUNT decomposition
on the NBA player-props panel (fs_nba_base.parquet; bookmaker-close no-vig proxy).

Challenger: Negative Binomial count distribution per market anchored to the
closing main-line no-vig over probability (nv_over), dispersion shape r_m by
maximum likelihood of realized counts on the training seasons only.
Baselines at alt-line rungs: the panel's Gaussian/Poisson proxy p_implied_* and
the player's strictly-prior empirical hit rate prior_hit_*.

Read-only inputs. Writes result.json under round_536 and registers 4 looks in
LOOK_LEDGER.jsonl. No real Kalshi ask is used.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as _stats
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research' / 'model_continuous'))
import look_ledger  # noqa: E402

SEED = 20261236
B = 2000
SAMPLE_ID = 'nba_count_decomp_altline_fs_wf_2023_2026'
FOLDS = [
    (1, '2024-25', ['2023-24']),
    (2, '2025-26', ['2023-24', '2024-25']),
]
MARKETS = ['player_points', 'player_rebounds', 'player_assists', 'player_threes']
PREFIX = {
    'player_points': 'pts', 'player_rebounds': 'reb',
    'player_assists': 'ast', 'player_threes': 'tpm',
}
YES_KS = list(range(1, 7))
NO_KS = list(range(1, 9))

ALT_COLS = []
for side, ks in [('yes', YES_KS), ('no', NO_KS)]:
    for k in ks:
        ALT_COLS += [f'alt_line_{side}_{k}', f'hit_{side}_{k}',
                     f'p_implied_{side}_{k}', f'prior_hit_{side}_{k}']
BASE_COLS = ['gid', 'pid', 'season', 'market', 'stat', 'line', 'nv_over',
             'actual', 'over'] + ALT_COLS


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
    hi = np.full(len(line), np.log(np.maximum(200.0, 2.0 * line + 200.0)))
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        mu = np.exp(mid)
        p_nb = r / (r + mu)
        sf = nbinom.sf(k, r, p_nb)
        take_hi = sf >= p_over
        hi = np.where(take_hi, mid, hi)
        lo = np.where(take_hi, lo, mid)
    return np.exp(0.5 * (lo + hi))


def fit_r_market(train_df, market):
    """MLE of NB shape r on training rows only (mean anchored to nv_over)."""
    sub = train_df[train_df['market'] == market]
    line = sub['line'].to_numpy(dtype=float)
    p = sub['nv_over'].to_numpy(dtype=float)
    actual = sub['actual'].to_numpy(dtype=float)
    assert np.all(np.isfinite(actual)) and np.all(actual == np.floor(actual))

    def neg_ll(log_r):
        r = float(np.exp(log_r))
        mu = nb_anchor_mu(line, p, r)
        p_nb = r / (r + mu)
        ll = nbinom.logpmf(actual, r, p_nb)
        if not np.all(np.isfinite(ll)):
            return 1e12
        return -float(np.sum(ll))

    opt = minimize_scalar(neg_ll, bounds=(np.log(0.25), np.log(500.0)),
                          method='bounded', options={'xatol': 1e-5})
    r_hat = float(np.exp(opt.x))
    return r_hat, float(-opt.fun), int(len(sub))


def build_alt_long(df, r_by_market, fold_label):
    """Long alt-line table for the rows of one test fold."""
    pieces = []
    for side, ks in [('yes', YES_KS), ('no', NO_KS)]:
        for k in ks:
            chunk = pd.DataFrame({
                'gid': df['gid'].to_numpy(),
                'pid': df['pid'].to_numpy(),
                'market': df['market'].to_numpy(),
                'fold': fold_label,
                'side': side,
                'k': k,
                'main_line': df['line'].to_numpy(dtype=float),
                'nv_over': df['nv_over'].to_numpy(dtype=float),
                'actual': df['actual'].to_numpy(dtype=float),
                'line': df[f'alt_line_{side}_{k}'].to_numpy(dtype=float),
                'y': df[f'hit_{side}_{k}'].to_numpy(dtype=float),
                'proxy': df[f'p_implied_{side}_{k}'].to_numpy(dtype=float),
                'prior': df[f'prior_hit_{side}_{k}'].to_numpy(dtype=float),
            })
            pieces.append(chunk)
    long = pd.concat(pieces, ignore_index=True)
    n_total = len(long)
    mask = (long['y'].notna() & long['proxy'].notna() &
            long['prior'].notna() & long['line'].notna() &
            np.isfinite(long['proxy']) & np.isfinite(long['prior']))
    dropped = long.loc[~mask].groupby(['side', 'k']).size().to_dict()
    long = long.loc[mask].reset_index(drop=True)
    # attach anchored NB mean and prediction
    mu = np.empty(len(long), dtype=float)
    for m in MARKETS:
        sel = (long['market'].to_numpy() == m)
        if sel.any():
            mu[sel] = nb_anchor_mu(long.loc[sel, 'main_line'].to_numpy(),
                                   long.loc[sel, 'nv_over'].to_numpy(),
                                   r_by_market[m])
    long['mu'] = mu
    p_yes = np.empty(len(long), dtype=float)
    for m in MARKETS:
        sel = (long['market'].to_numpy() == m)
        if not sel.any():
            continue
        r = r_by_market[m]
        p_nb = r / (r + mu[sel])
        F = nbinom.cdf(np.floor(long.loc[sel, 'line'].to_numpy(dtype=float)).astype(int),
                       r, p_nb)
        p_yes[sel] = 1.0 - F
    long['p_nb'] = np.where(long['side'].to_numpy() == 'yes', p_yes, 1.0 - p_yes)
    long['p_nb_clip'] = np.clip(long['p_nb'], 1e-6, 1 - 1e-6)
    long['proxy_clip'] = np.clip(long['proxy'], 1e-6, 1 - 1e-6)
    long['prior_clip'] = np.clip(long['prior'], 1e-6, 1 - 1e-6)
    return long, n_total, {f'{s}_{k}': int(v) for (s, k), v in dropped.items()}


def brier(p, y):
    return np.mean((p - y) ** 2)


def logloss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def main():
    cap = look_ledger.check_planned_looks({SAMPLE_ID: 3})
    print('look capacity:', json.dumps(cap), flush=True)
    raw = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nba_base.parquet',
                          columns=BASE_COLS)
    raw['gid'] = raw['gid'].astype(str)
    print('panel rows', len(raw), 'games', raw['gid'].nunique(),
          'seasons', raw['season'].value_counts().sort_index().to_dict(),
          'markets', raw['market'].value_counts().to_dict(), flush=True)
    # data checks
    checks = {}
    checks['over_match'] = float(((raw['actual'] > raw['line']).astype(int)
                                  == raw['over']).mean())
    checks['null_actual'] = int(raw['actual'].isna().sum())
    checks['null_nv_over'] = int(raw['nv_over'].isna().sum())
    checks['null_line'] = int(raw['line'].isna().sum())
    checks['integer_main_lines'] = int((raw['line'] % 1 == 0).sum())
    assert checks['over_match'] == 1.0 and checks['null_actual'] == 0
    assert checks['null_nv_over'] == 0 and checks['null_line'] == 0
    assert checks['integer_main_lines'] == 0

    # folds
    fold_gids = {}
    r_rows = []
    long_parts = []
    fold_meta = []
    for fid, test_season, train_seasons in FOLDS:
        train = raw[raw['season'].isin(train_seasons)]
        test = raw[raw['season'] == test_season]
        tg = set(train['gid'].unique())
        eg = set(test['gid'].unique())
        assert len(tg & eg) == 0, 'gid overlap train/test'
        fold_gids[fid] = eg
        r_by_market = {}
        for m in MARKETS:
            r_hat, ll_hat, n_train = fit_r_market(train, m)
            r_by_market[m] = r_hat
            r_rows.append(dict(fold=fid, market=m, r=r_hat, train_ll=ll_hat,
                               n_train=n_train))
            print(f'fold {fid} {m}: r={r_hat:.4f} train LL={ll_hat:.2f} '
                  f'n_train={n_train}', flush=True)
        long, n_total, dropped = build_alt_long(test, r_by_market, fid)
        long_parts.append(long)
        # anchor sanity: main-line prediction from the same NB parameters
        anchor_err = []
        for m in MARKETS:
            sub = test[test['market'] == m]
            if len(sub) == 0:
                continue
            mu = nb_anchor_mu(sub['line'].to_numpy(dtype=float),
                              sub['nv_over'].to_numpy(dtype=float), r_by_market[m])
            r = r_by_market[m]
            p_nb = r / (r + mu)
            sf = nbinom.sf(np.floor(sub['line'].to_numpy(dtype=float)).astype(int), r, p_nb)
            anchor_err.append(float(np.max(np.abs(sf - sub['nv_over'].to_numpy()))))
        fold_meta.append(dict(
            fold=fid, test_season=test_season, train_seasons=train_seasons,
            n_train_rows=int(len(train)), n_test_rows=int(len(test)),
            n_games_train=int(len(tg)), n_games_test=int(len(eg)),
            n_alt_total=int(n_total), n_alt_scored=int(len(long)),
            dropped=dropped,
            anchor_max_abs_err=float(max(anchor_err)) if anchor_err else None,
            r_by_market=r_by_market,
        ))
    long = pd.concat(long_parts, ignore_index=True)
    assert len(fold_gids[1] & fold_gids[2]) == 0, 'test fold gid overlap'
    print('alt observations scored:', len(long), 'games', long['gid'].nunique(),
          'drop total', sum(m['n_alt_total'] - m['n_alt_scored'] for m in fold_meta),
          flush=True)
    print('anchor max err per fold', [m['anchor_max_abs_err'] for m in fold_meta])

    y = long['y'].to_numpy(dtype=float)
    d_proxy = (long['p_nb'].to_numpy() - y) ** 2 - \
              (long['proxy'].to_numpy() - y) ** 2
    d_prior = (long['p_nb'].to_numpy() - y) ** 2 - \
              (long['prior'].to_numpy() - y) ** 2
    ll_d_proxy = (-(y * np.log(long['p_nb_clip']) + (1 - y) * np.log(1 - long['p_nb_clip']))) - \
                 (-(y * np.log(long['proxy_clip']) + (1 - y) * np.log(1 - long['proxy_clip'])))
    long['d_proxy'] = d_proxy
    long['d_prior'] = d_prior
    long['ll_d_proxy'] = ll_d_proxy

    yes = long['side'].to_numpy() == 'yes'
    no = long['side'].to_numpy() == 'no'

    def slice_metrics(mask):
        sub = long.loc[mask]
        e = cluster_boot_mean_diff(sub['d_proxy'].to_numpy(),
                                   sub['gid'].to_numpy())
        e_ll = cluster_boot_mean_diff(sub['ll_d_proxy'].to_numpy(),
                                      sub['gid'].to_numpy())
        return dict(
            n=int(mask.sum()), n_games=int(sub['gid'].nunique()),
            delta_brier=e['effect'], delta_brier_ci=e['ci'],
            boot_sd=e['boot_sd'], p_norm=e['p_norm'],
            delta_logloss=e_ll['effect'], delta_logloss_ci=e_ll['ci'],
            brier_nb=brier(sub['p_nb'].to_numpy(), sub['y'].to_numpy()),
            brier_proxy=brier(sub['proxy'].to_numpy(), sub['y'].to_numpy()),
            brier_prior=brier(sub['prior'].to_numpy(), sub['y'].to_numpy()),
            ll_nb=logloss(sub['p_nb'].to_numpy(), sub['y'].to_numpy()),
            ll_proxy=logloss(sub['proxy'].to_numpy(), sub['y'].to_numpy()),
            ll_prior=logloss(sub['prior'].to_numpy(), sub['y'].to_numpy()),
            mean_nb=float(sub['p_nb'].mean()),
            mean_proxy=float(sub['proxy'].mean()),
            mean_prior=float(sub['prior'].mean()),
            hit=float(sub['y'].mean()),
        )

    all_mask = np.ones(len(long), dtype=bool)
    looks = {}
    looks['nb_vs_proxy_all_alt_dBrier'] = slice_metrics(all_mask)
    looks['nb_vs_proxy_yes_alt_dBrier'] = slice_metrics(yes)
    looks['nb_vs_proxy_no_alt_dBrier'] = slice_metrics(no)
    e4 = cluster_boot_mean_diff(d_prior, long['gid'].to_numpy())
    sub4 = long
    nb_vs_prior_desc = dict(
        n=int(len(long)), n_games=int(long['gid'].nunique()),
        delta_brier=e4['effect'], delta_brier_ci=e4['ci'],
        boot_sd=e4['boot_sd'], p_norm=e4['p_norm'],
        brier_nb=brier(sub4['p_nb'].to_numpy(), sub4['y'].to_numpy()),
        brier_prior=brier(sub4['prior'].to_numpy(), sub4['y'].to_numpy()),
        ll_nb=logloss(sub4['p_nb'].to_numpy(), sub4['y'].to_numpy()),
        ll_prior=logloss(sub4['prior'].to_numpy(), sub4['y'].to_numpy()),
        mean_nb=float(sub4['p_nb'].mean()),
        mean_prior=float(sub4['prior'].mean()),
        hit=float(sub4['y'].mean()),
    )
    pvals = [looks[k]['p_norm'] for k in looks]
    adj = holm(pvals)
    look_rows = []
    for (name, d), q in zip(looks.items(), adj):
        d['holm_p'] = float(q)
        ci = (d['delta_brier_ci'][0], d['delta_brier_ci'][1])
        if not (ci[0] < d['delta_brier'] < ci[1]):
            ci = (d['delta_brier'] - 1.96 * abs(d['delta_brier'] - ci[0]),
                  d['delta_brier'] + 1.96 * abs(ci[1] - d['delta_brier']))
        row = look_ledger.register_look(SAMPLE_ID, '536', name,
                                        float(d['delta_brier']), tuple(ci), int(d['n']))
        look_rows.append(row)
        print(f"look {name}: n={d['n']} dBrier={d['delta_brier']:+.6f} "
              f"CI=[{d['delta_brier_ci'][0]:+.6f},{d['delta_brier_ci'][1]:+.6f}] "
              f"p={d['p_norm']:.3g} Holm={q:.3g}", flush=True)

    # descriptors
    by_market_fold = {}
    for (m, f), sub in long.groupby(['market', 'fold'], sort=True):
        e = cluster_boot_mean_diff(sub['d_proxy'].to_numpy(), sub['gid'].to_numpy())
        by_market_fold[f'{m}|fold{f}'] = dict(
            n=int(len(sub)), n_games=int(sub['gid'].nunique()),
            delta_brier=e['effect'], delta_brier_ci=e['ci'], p_norm=e['p_norm'],
            delta_logloss=float(sub['ll_d_proxy'].mean()),
            brier_nb=float(brier(sub['p_nb'].to_numpy(), sub['y'].to_numpy())),
            brier_proxy=float(brier(sub['proxy'].to_numpy(), sub['y'].to_numpy())),
            hit=float(sub['y'].mean()), mean_nb=float(sub['p_nb'].mean()),
            mean_proxy=float(sub['proxy'].mean()),
        )
    by_cushion = {}
    for (side, k), sub in long.groupby(['side', 'k'], sort=True):
        e = cluster_boot_mean_diff(sub['d_proxy'].to_numpy(), sub['gid'].to_numpy())
        by_cushion[f'{side}_{k}'] = dict(
            n=int(len(sub)), delta_brier=e['effect'], delta_brier_ci=e['ci'],
            p_norm=e['p_norm'], hit=float(sub['y'].mean()),
            mean_nb=float(sub['p_nb'].mean()), mean_proxy=float(sub['proxy'].mean()),
            mean_prior=float(sub['prior'].mean()),
            brier_nb=float(brier(sub['p_nb'].to_numpy(), sub['y'].to_numpy())),
            brier_proxy=float(brier(sub['proxy'].to_numpy(), sub['y'].to_numpy())),
        )
    # calibration bands by NB predicted prob
    bands = [(0.50, 0.70), (0.70, 0.80), (0.80, 0.85), (0.85, 0.90),
             (0.90, 0.95), (0.95, 1.01)]
    cal_bands = {}
    for lo, hi in bands:
        m = (long['p_nb'].to_numpy() >= lo) & (long['p_nb'].to_numpy() < hi)
        if m.sum() == 0:
            continue
        sub = long.loc[m]
        cal_bands[f'{lo:.2f}_{hi:.2f}'] = dict(
            n=int(m.sum()), hit=float(sub['y'].mean()),
            mean_nb=float(sub['p_nb'].mean()),
            mean_proxy=float(sub['proxy'].mean()),
            mean_prior=float(sub['prior'].mean()),
        )
    # row-equal-weight sensitivity: average predictions over k within row-side
    rowg = long.groupby(['gid', 'pid', 'market', 'side', 'fold'], sort=False)
    eq = rowg.agg(y=('y', 'mean'), p_nb=('p_nb', 'mean'),
                  proxy=('proxy', 'mean'), prior=('prior', 'mean')).reset_index()
    d_eq_proxy = (eq['p_nb'] - eq['y']) ** 2 - (eq['proxy'] - eq['y']) ** 2
    e_eq = cluster_boot_mean_diff(d_eq_proxy.to_numpy(), eq['gid'].to_numpy())
    d_eq_prior = (eq['p_nb'] - eq['y']) ** 2 - (eq['prior'] - eq['y']) ** 2
    e_eq_prior = cluster_boot_mean_diff(d_eq_prior.to_numpy(), eq['gid'].to_numpy())
    row_equal = dict(
        n_rows=int(len(eq)), n_games=int(eq['gid'].nunique()),
        delta_brier_vs_proxy=e_eq['effect'], ci=e_eq['ci'], p_norm=e_eq['p_norm'],
        delta_brier_vs_prior=e_eq_prior['effect'], ci_prior=e_eq_prior['ci'],
        p_norm_prior=e_eq_prior['p_norm'],
    )
    # prior-vs-proxy direct difference (descriptive)
    d_pv = (long['proxy'].to_numpy() - y) ** 2 - (long['prior'].to_numpy() - y) ** 2
    e_pv = cluster_boot_mean_diff(d_pv, long['gid'].to_numpy())
    prior_vs_proxy = dict(effect=e_pv['effect'], ci=e_pv['ci'], p_norm=e_pv['p_norm'])

    result = dict(
        round=536, generated_seed=SEED, bootstrap_draws=B, sample_id=SAMPLE_ID,
        panel=dict(rows=int(len(raw)), games=int(raw['gid'].nunique()),
                   seasons=raw['season'].value_counts().sort_index().to_dict(),
                   markets=raw['market'].value_counts().to_dict()),
        checks=checks, folds=fold_meta, r_fits=r_rows,
        alt_n_total=int(sum(m['n_alt_total'] for m in fold_meta)),
        alt_n_scored=int(len(long)),
        looks={k: {'n': v['n'], 'n_games': v['n_games'],
                   'delta_brier': v['delta_brier'],
                   'delta_brier_ci': v['delta_brier_ci'],
                   'boot_sd': v['boot_sd'], 'p_norm': v['p_norm'],
                   'holm_p': v['holm_p'],
                   'delta_logloss': v.get('delta_logloss'),
                   'delta_logloss_ci': v.get('delta_logloss_ci'),
                   'brier_nb': v['brier_nb'], 'brier_proxy': v['brier_proxy'],
                   'brier_prior': v['brier_prior'],
                   'll_nb': v['ll_nb'], 'll_proxy': v.get('ll_proxy'),
                   'll_prior': v['ll_prior'],
                   'hit': v['hit'], 'mean_nb': v['mean_nb'],
                   'mean_proxy': v['mean_proxy'], 'mean_prior': v['mean_prior']}
               for k, v in looks.items()},
        nb_vs_prior_descriptive=nb_vs_prior_desc,
        by_market_fold=by_market_fold, by_cushion=by_cushion,
        cal_bands=cal_bands, row_equal_weight=row_equal,
        prior_vs_proxy_descriptive=prior_vs_proxy,
        looks_registered=look_rows,
        real_kalshi_comparisons=0, held_out_oos=0, promotions=0,
    )
    with open(OUT / 'result.json', 'w') as f:
        json.dump(result, f, indent=2)
    print('wrote result.json; r_fits:', json.dumps(r_rows), flush=True)
    print('row_equal:', json.dumps(row_equal), flush=True)
    print('prior_vs_proxy:', json.dumps(prior_vs_proxy), flush=True)


if __name__ == '__main__':
    main()
