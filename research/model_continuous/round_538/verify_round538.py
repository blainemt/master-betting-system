"""Independent verification for round 538.

Re-derives the alt-line predictions from the panel + the stored dispersion fits
in result.json and checks the three registered looks, counts, fold disjointness,
anchor accuracy and ledger rows. Writes verification.json.
"""
import json
import numpy as np
import pandas as pd
from pathlib import Path
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
COLS = ['event_id', 'pid', 'player', 'market', 'line', 'modal',
        'market_p', 'y', 'actual', 'season', 'gid']
MARKETS = ['player_points', 'player_shots_on_goal']


def nb_anchor_mu(line, p_over, r, iters=80):
    line = np.asarray(line, float)
    p_over = np.clip(np.asarray(p_over, float), 1e-8, 1 - 1e-8)
    k = np.floor(line).astype(int)
    lo = np.full(len(line), np.log(1e-4))
    hi = np.full(len(line), np.log(np.maximum(300.0, 2 * line + 300.0)))
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        mu = np.exp(mid)
        sf = nbinom.sf(k, r, r / (r + mu))
        th = sf >= p_over
        hi = np.where(th, mid, hi)
        lo = np.where(th, lo, mid)
    return np.exp(0.5 * (lo + hi))


def poisson_anchor_lam(line, p_over, iters=80):
    line = np.asarray(line, float)
    p_over = np.clip(np.asarray(p_over, float), 1e-8, 1 - 1e-8)
    k = np.floor(line).astype(int)
    lo = np.full(len(line), np.log(1e-4))
    hi = np.full(len(line), np.log(np.maximum(300.0, 2 * line + 300.0)))
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        lam = np.exp(mid)
        sf = poisson.sf(k, lam)
        th = sf >= p_over
        hi = np.where(th, mid, hi)
        lo = np.where(th, lo, mid)
    return np.exp(0.5 * (lo + hi))


def main():
    res = json.load(open(OUT / 'result.json'))
    checks = []

    def chk(name, cond, detail=''):
        checks.append({'check': name, 'pass': bool(cond), 'detail': str(detail)})

    raw = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' /
                          'fs_nhl_contracts_features.parquet', columns=COLS)
    raw['gid'] = raw['gid'].astype(str)
    raw['event_id'] = raw['event_id'].astype(str)
    raw['pid'] = raw['pid'].astype(str)

    chk('panel_rows', len(raw) == 14298, len(raw))
    chk('panel_games', raw['gid'].nunique() == 389, raw['gid'].nunique())
    chk('panel_seasons', raw['season'].value_counts().sort_index().to_dict() ==
        {'2023-24': 4023, '2024-25': 3035, '2025-26': 3093, '2026-27': 4147},
        raw['season'].value_counts().sort_index().to_dict())
    chk('y_match', float((raw['y'] == (raw['actual'] > raw['line']).astype(int)).mean()) == 1.0)
    chk('main_dup_key', int(raw[raw['modal']].duplicated(['event_id', 'pid', 'market']).sum()) == 0)

    main = raw[raw['modal']][['event_id', 'pid', 'market', 'line', 'market_p']].rename(
        columns={'line': 'modal_line', 'market_p': 'main_p'})
    alt = raw[~raw['modal']].merge(main, on=['event_id', 'pid', 'market'], how='left')
    chk('alt_rows_total', len(alt) == 1432, len(alt))
    chk('alt_missing_main_p', int(alt['main_p'].isna().sum()) == 0)
    chk('alt_missing_main_line', int(alt['modal_line'].isna().sum()) == 0)

    # folds and stored r
    r_by_fold = {f['fold']: f['r_by_market'] for f in res['folds']}
    train_gids = {1: set(raw[raw['season'] == '2023-24']['gid'].unique()),
                  2: set(raw[raw['season'].isin(['2023-24', '2024-25'])]['gid'].unique()),
                  3: set(raw[raw['season'].isin(['2023-24', '2024-25', '2025-26'])]['gid'].unique())}
    test_gids = {1: set(raw[raw['season'] == '2024-25']['gid'].unique()),
                 2: set(raw[raw['season'] == '2025-26']['gid'].unique()),
                 3: set(raw[raw['season'] == '2026-27']['gid'].unique())}
    chk('fold1_train_test_disjoint', len(train_gids[1] & test_gids[1]) == 0)
    chk('fold2_train_test_disjoint', len(train_gids[2] & test_gids[2]) == 0)
    chk('fold3_train_test_disjoint', len(train_gids[3] & test_gids[3]) == 0)
    chk('test_folds_disjoint', len(test_gids[1] & test_gids[2]) == 0 and
        len(test_gids[1] & test_gids[3]) == 0 and len(test_gids[2] & test_gids[3]) == 0)

    # rebuild per-fold alt tables and validate counts + anchor
    parts = []
    anchor_max = []
    for fid, test_season in [(1, '2024-25'), (2, '2025-26'), (3, '2026-27')]:
        sub = alt[alt['season'] == test_season].copy()
        rmap = r_by_fold[fid]
        mu = np.empty(len(sub))
        lam = np.empty(len(sub))
        for m in MARKETS:
            sel = sub['market'].to_numpy() == m
            mu[sel] = nb_anchor_mu(sub.loc[sel, 'modal_line'].to_numpy(float),
                                   sub.loc[sel, 'main_p'].to_numpy(float), rmap[m])
            lam[sel] = poisson_anchor_lam(sub.loc[sel, 'modal_line'].to_numpy(float),
                                          sub.loc[sel, 'main_p'].to_numpy(float))
        k = np.floor(sub['line'].to_numpy(float)).astype(int)
        p_nb = np.empty(len(sub))
        p_po = np.empty(len(sub))
        for m in MARKETS:
            sel = sub['market'].to_numpy() == m
            r = rmap[m]
            p_nb[sel] = 1.0 - nbinom.cdf(k[sel], r, r / (r + mu[sel]))
            p_po[sel] = 1.0 - poisson.cdf(k[sel], lam[sel])
        sub['p_nb'] = np.clip(p_nb, 1e-6, 1 - 1e-6)
        sub['p_pois'] = np.clip(p_po, 1e-6, 1 - 1e-6)
        sub['p_mkt'] = np.clip(sub['market_p'].to_numpy(float), 1e-6, 1 - 1e-6)
        sub['fold'] = fid
        parts.append(sub)
        # anchor check on test main-line rows
        tmain = raw[(raw['season'] == test_season) & (raw['modal'])]
        for m in MARKETS:
            s = tmain[tmain['market'] == m]
            if len(s) == 0:
                continue
            r = rmap[m]
            mu2 = nb_anchor_mu(s['line'].to_numpy(float), s['market_p'].to_numpy(float), r)
            sf = nbinom.sf(np.floor(s['line'].to_numpy(float)).astype(int),
                           r, r / (r + mu2))
            anchor_max.append(float(np.max(np.abs(sf - s['market_p'].to_numpy()))))
    long = pd.concat(parts, ignore_index=True)
    chk('alt_scored_count', len(long) == 615, len(long))
    chk('alt_scored_games', long['gid'].nunique() == 240, long['gid'].nunique())
    chk('fold1_alt_count', int((long['fold'] == 1).sum()) == 145)
    chk('fold2_alt_count', int((long['fold'] == 2).sum()) == 169)
    chk('fold3_alt_count', int((long['fold'] == 3).sum()) == 301)
    chk('anchor_max_err', max(anchor_max) < 1e-7, max(anchor_max))
    fits = res['r_fits']
    chk('r_all_in_bounds', all(0.25 <= f['r'] <= 500.0 + 1e-6 for f in fits),
        [(f['market'], f['fold'], round(f['r'], 4)) for f in fits])
    chk('r_train_ll_finite', all(f['train_ll'] > -1e6 and np.isfinite(f['train_ll'])
                                  for f in fits),
        [round(f['train_ll'], 1) for f in fits])
    chk('r_sog_interior', all(0.25 < r_by_fold[f]['player_shots_on_goal'] < 500.0
                              for f in (1, 2, 3)),
        [r_by_fold[f]['player_shots_on_goal'] for f in (1, 2, 3)])
    chk('r_points_at_upper_bound',
        all(abs(r_by_fold[f]['player_points'] - 500.0) < 0.01 for f in (1, 2, 3)),
        [r_by_fold[f]['player_points'] for f in (1, 2, 3)])

    y = long['y'].to_numpy(float)
    d_pois = (long['p_nb'].to_numpy() - y) ** 2 - (long['p_pois'].to_numpy() - y) ** 2
    d_mkt = (long['p_nb'].to_numpy() - y) ** 2 - (long['p_mkt'].to_numpy() - y) ** 2
    all_m = np.ones(len(long), bool)
    sog_m = long['market'].to_numpy() == 'player_shots_on_goal'

    def meanv(d, mask):
        return float(np.mean(d[mask]))

    exp = {
        'nb_vs_poisson_all_alt_dBrier': meanv(d_pois, all_m),
        'nb_vs_market_all_alt_dBrier': meanv(d_mkt, all_m),
        'nb_vs_market_sog_dBrier': meanv(d_mkt, sog_m),
    }
    for name, val in exp.items():
        got = res['looks'][name]['delta_brier']
        chk(f'look_recompute_{name}', abs(got - val) < 1e-9,
            f'recomp={val:.9f} stored={got:.9f}')

    # brier component checks
    lk = res['looks']
    chk('look1_n', lk['nb_vs_poisson_all_alt_dBrier']['n'] == 615)
    chk('look2_n', lk['nb_vs_market_all_alt_dBrier']['n'] == 615)
    chk('look3_n', lk['nb_vs_market_sog_dBrier']['n'] == 511)
    chk('look1_delta_equals_brier_diff',
        abs((lk['nb_vs_poisson_all_alt_dBrier']['brier_nb'] -
             lk['nb_vs_poisson_all_alt_dBrier']['brier_base']) -
            lk['nb_vs_poisson_all_alt_dBrier']['delta_brier']) < 1e-9)
    chk('look2_delta_equals_brier_diff',
        abs((lk['nb_vs_market_all_alt_dBrier']['brier_nb'] -
             lk['nb_vs_market_all_alt_dBrier']['brier_base']) -
            lk['nb_vs_market_all_alt_dBrier']['delta_brier']) < 1e-9)
    chk('brier_nb_from_table',
        abs(float(np.mean((long['p_nb'].to_numpy() - y) ** 2)) -
            lk['nb_vs_market_all_alt_dBrier']['brier_nb']) < 1e-9)
    chk('brier_mkt_from_table',
        abs(float(np.mean((long['p_mkt'].to_numpy() - y) ** 2)) -
            lk['nb_vs_market_all_alt_dBrier']['brier_base']) < 1e-9)
    chk('hit_from_table',
        abs(float(np.mean(y)) - lk['nb_vs_market_all_alt_dBrier']['hit']) < 1e-9)

    # CI contains effect and Holm >= raw p
    for name, v in lk.items():
        chk(f'ci_contains_effect_{name}',
            v['delta_brier_ci'][0] <= v['delta_brier'] <= v['delta_brier_ci'][1])
        chk(f'holm_ge_p_{name}', v['holm_p'] >= v['p_norm'] - 1e-12)

    # row-equal and poisson-vs-market point checks
    eq = long.groupby(['gid', 'pid', 'market', 'fold'], sort=False).agg(
        y=('y', 'mean'), p_nb=('p_nb', 'mean'),
        p_pois=('p_pois', 'mean'), p_mkt=('p_mkt', 'mean')).reset_index()
    chk('row_equal_n', len(eq) == res['row_equal_weight']['n_player_games'])
    eq_mkt = float(np.mean((eq['p_nb'] - eq['y']) ** 2 - (eq['p_mkt'] - eq['y']) ** 2))
    chk('row_equal_vs_market_point',
        abs(eq_mkt - res['row_equal_weight']['delta_brier_vs_market']) < 1e-9,
        f'{eq_mkt:.9f}')
    pv = float(np.mean((long['p_pois'].to_numpy() - y) ** 2 -
                       (long['p_mkt'].to_numpy() - y) ** 2))
    chk('poisson_vs_market_point',
        abs(pv - res['poisson_vs_market_descriptive']['effect']) < 1e-9, f'{pv:.9f}')

    # ledger rows
    led = [json.loads(l) for l in open(ROOT / 'research' / 'model_continuous' /
                                       'LOOK_LEDGER.jsonl') if l.strip()]
    fix_rows = [r for r in led if r.get('sample_id') ==
                'nhl_count_decomp_altline_fs_wf_2023_2027']
    chk('ledger_rows_3', len(fix_rows) == 3, len(fix_rows))
    chk('ledger_round', all(r.get('round') == '538' for r in fix_rows))
    for r in fix_rows:
        v = lk[r['variant']]
        chk(f"ledger_effect_match_{r['variant']}",
            abs(r['effect'] - v['delta_brier']) < 1e-9)

    chk('real_kalshi_zero', res['real_kalshi_comparisons'] == 0)
    chk('held_out_zero', res['held_out_oos'] == 0)
    chk('promotions_zero', res['promotions'] == 0)

    n_pass = sum(c['pass'] for c in checks)
    out = {'round': 538, 'n_checks': len(checks), 'n_pass': n_pass,
           'all_pass': n_pass == len(checks), 'checks': checks}
    with open(OUT / 'verification.json', 'w') as f:
        json.dump(out, f, indent=2)
    print(f'VERIFY {n_pass}/{len(checks)} PASS')
    for c in checks:
        if not c['pass']:
            print('FAIL:', c['check'], c['detail'])


if __name__ == '__main__':
    main()
