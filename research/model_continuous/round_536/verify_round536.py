"""Independent verification of round 536 result.json against the raw panel.

Recomputes counts, folds, anchored Negative Binomial probabilities from the
stored dispersion parameters r, the three registered looks, descriptive
aggregates and the row-equal-weight sensitivity with a fresh implementation.
Writes verification.json and exits nonzero on any failed check.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as _stats
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RAW = ROOT / 'research' / 'freebuff_runs' / 'fs_nba_base.parquet'
SEED = 20261236
B = 2000
SAMPLE_ID = 'nba_count_decomp_altline_fs_wf_2023_2026'
FOLDS = [(1, '2024-25', ['2023-24']), (2, '2025-26', ['2023-24', '2024-25'])]
MARKETS = ['player_points', 'player_rebounds', 'player_assists', 'player_threes']
PREFIX = {'player_points': 'pts', 'player_rebounds': 'reb',
          'player_assists': 'ast', 'player_threes': 'tpm'}
YES_KS = list(range(1, 7))
NO_KS = list(range(1, 9))

checks = []


def add(name, ok, detail=''):
    checks.append(dict(name=name, ok=bool(ok), detail=str(detail)))
    if not ok:
        print('FAIL', name, detail)


def anchor_mu(line, p_over, r, iters=80):
    line = np.asarray(line, dtype=float)
    p_over = np.clip(np.asarray(p_over, dtype=float), 1e-8, 1 - 1e-8)
    k = np.floor(line).astype(int)
    lo = np.full(len(line), np.log(1e-4))
    hi = np.full(len(line), np.log(np.maximum(200.0, 2.0 * line + 200.0)))
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        mu = np.exp(mid)
        sf = nbinom.sf(k, r, r / (r + mu))
        take_hi = sf >= p_over
        hi = np.where(take_hi, mid, hi)
        lo = np.where(take_hi, lo, mid)
    return np.exp(0.5 * (lo + hi))


def boot(diff, gid):
    d = pd.DataFrame({'d': np.asarray(diff, dtype=float),
                      'g': np.asarray(gid)})
    g = d.groupby('g', sort=False)['d'].agg(['sum', 'count'])
    sums, cnts = g['sum'].to_numpy(), g['count'].to_numpy()
    G = len(cnts)
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, G, size=(B, G))
    b = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)
    est = float(sums.sum() / cnts.sum())
    sd = float(np.std(b, ddof=1))
    lo, hi = np.percentile(b, [2.5, 97.5])
    p = float(2 * _stats.norm.sf(abs(est) / sd)) if sd > 0 else 1.0
    return est, [float(lo), float(hi)], p, sd, G


def main():
    res = json.load(open(OUT / 'result.json'))
    raw = pd.read_parquet(RAW)
    raw['gid'] = raw['gid'].astype(str)

    add('panel_rows', len(raw) == res['panel']['rows'] == 73943, len(raw))
    add('panel_games', raw['gid'].nunique() == res['panel']['games'] == 1297)
    add('seasons', raw['season'].value_counts().sort_index().to_dict()
        == res['panel']['seasons'])
    add('markets', raw['market'].value_counts().to_dict()
        == res['panel']['markets'])
    add('over_matches_actual', int(((raw['actual'] > raw['line']).astype(int)
                                   != raw['over']).sum()) == 0)
    add('no_integer_main_lines', int((raw['line'] % 1 == 0).sum()) == 0)
    add('no_null_actual_nv_line', int(raw[['actual', 'nv_over', 'line']]
                                      .isna().sum().sum()) == 0)

    # folds and stored r
    r_store = {}
    for f in res['folds']:
        fid = f['fold']
        train = raw[raw['season'].isin(f['train_seasons'])]
        test = raw[raw['season'] == f['test_season']]
        add(f'fold{f}_train_games', len(train) == f['n_train_rows']
            and train['gid'].nunique() == f['n_games_train'])
        add(f'fold{f}_test_games', len(test) == f['n_test_rows']
            and test['gid'].nunique() == f['n_games_test'])
        overlap = set(train['gid']) & set(test['gid'])
        add(f'fold{f}_gid_disjoint', len(overlap) == 0, len(overlap))
        r_store[fid] = f['r_by_market']
    g1 = set(raw.loc[raw['season'] == '2024-25', 'gid'])
    g2 = set(raw.loc[raw['season'] == '2025-26', 'gid'])
    add('test_folds_disjoint', len(g1 & g2) == 0)
    add('r_range', all(0.25 <= v <= 500 for d in r_store.values()
                       for v in d.values()))

    # r fit local optimality check using training LL (fresh implementation)
    for f in res['folds']:
        train = raw[raw['season'].isin(f['train_seasons'])]
        for m in MARKETS:
            sub = train[train['market'] == m]
            line = sub['line'].to_numpy(float)
            p = sub['nv_over'].to_numpy(float)
            act = sub['actual'].to_numpy(float)

            def nll(r):
                mu = anchor_mu(line, p, r)
                return -float(np.sum(nbinom.logpmf(act, r, r / (r + mu))))
            r0 = r_store[f['fold']][m]
            ll0 = -nll(r0)
            rep = [x for x in res['r_fits'] if x['fold'] == f['fold']
                   and x['market'] == m][0]
            add(f"r_fit_ll_repro_f{f['fold']}_{m}",
                abs(ll0 - rep['train_ll']) < 1e-4,
                f'{ll0:.2f} vs {rep["train_ll"]:.2f}')
            add(f"r_fit_local_opt_f{f['fold']}_{m}",
                nll(r0 * 0.98) >= nll(r0) - 1e-6 and nll(r0 * 1.02) >= nll(r0) - 1e-6,
                f'nll r0={nll(r0):.2f} lo={nll(r0*0.98):.2f} hi={nll(r0*1.02):.2f}')

    # rebuild long table fresh
    pieces = []
    for fid, test_season, train_seasons in FOLDS:
        test = raw[raw['season'] == test_season].reset_index(drop=True)
        mu = np.zeros(len(test), dtype=float)
        p_yes = np.zeros(len(test), dtype=float)
        for m in MARKETS:
            sel = (test['market'].to_numpy() == m)
            r = r_store[fid][m]
            mu[sel] = anchor_mu(test.loc[sel, 'line'].to_numpy(float),
                                test.loc[sel, 'nv_over'].to_numpy(float), r)
            # main-line anchor check
            sf = nbinom.sf(np.floor(test.loc[sel, 'line'].to_numpy(float)).astype(int),
                           r, r / (r + mu[sel]))
            err = float(np.max(np.abs(sf - test.loc[sel, 'nv_over'].to_numpy(float))))
            fm = [x for x in res['folds'] if x['fold'] == fid][0]
            add(f"anchor_err_f{fid}_{m}", err < 1e-8, err)
        for side, ks in [('yes', YES_KS), ('no', NO_KS)]:
            for k in ks:
                y = test[f'hit_{side}_{k}'].to_numpy(float)
                px = test[f'p_implied_{side}_{k}'].to_numpy(float)
                pr = test[f'prior_hit_{side}_{k}'].to_numpy(float)
                al = test[f'alt_line_{side}_{k}'].to_numpy(float)
                keep = (np.isfinite(y) & np.isfinite(px) & np.isfinite(pr)
                        & np.isfinite(al))
                if not keep.any():
                    continue
                pn_all = np.empty(keep.sum())
                sub_mu = mu[keep]
                sub_line = al[keep]
                sub_mkt = test['market'].to_numpy()[keep]
                for m in MARKETS:
                    sm = sub_mkt == m
                    if not sm.any():
                        continue
                    r = r_store[fid][m]
                    F = nbinom.cdf(np.floor(sub_line[sm]).astype(int), r,
                                   r / (r + sub_mu[sm]))
                    py = 1.0 - F
                    pn_all[sm] = py if side == 'yes' else 1.0 - py
                pieces.append(pd.DataFrame({
                    'gid': test['gid'].to_numpy()[keep],
                    'pid': test['pid'].to_numpy()[keep],
                    'market': sub_mkt,
                    'fold': fid, 'side': side, 'k': k,
                    'y': y[keep], 'proxy': px[keep], 'prior': pr[keep],
                    'p_nb': pn_all, 'line': sub_line,
                    'actual': test['actual'].to_numpy(float)[keep],
                }))
    long = pd.concat(pieces, ignore_index=True)
    add('alt_n_scored', len(long) == res['alt_n_scored'] == 558506, len(long))
    add('alt_n_total', res['alt_n_total'] == 689234, res['alt_n_total'])
    add('no_dup_keys', int(long.duplicated(
        ['gid', 'pid', 'market', 'side', 'k']).sum()) == 0)
    add('y_binary', set(np.unique(long['y'])) <= {0.0, 1.0})
    # hit consistency with actual / alt line
    is_yes = (long['side'].to_numpy() == 'yes')
    ychk = np.where(is_yes, (long['actual'].to_numpy() > long['line'].to_numpy()),
                    (long['actual'].to_numpy() < long['line'].to_numpy())).astype(float)
    add('hit_matches_actual_vs_altline',
        int((ychk != long['y'].to_numpy()).sum()) == 0)
    add('p_nb_in_01', bool(((long['p_nb'] > 0) & (long['p_nb'] < 1)).all()))
    add('proxy_prior_in_01',
        bool(((long['proxy'] >= 0) & (long['proxy'] <= 1)).all()
             and ((long['prior'] >= 0) & (long['prior'] <= 1)).all()))
    add('scored_games_874', long['gid'].nunique() == 874)

    y = long['y'].to_numpy(float)
    d = (long['p_nb'].to_numpy() - y) ** 2 - (long['proxy'].to_numpy() - y) ** 2
    masks = {
        'nb_vs_proxy_all_alt_dBrier': np.ones(len(long), bool),
        'nb_vs_proxy_yes_alt_dBrier': long['side'].to_numpy() == 'yes',
        'nb_vs_proxy_no_alt_dBrier': long['side'].to_numpy() == 'no',
    }
    for name, mask in masks.items():
        est, ci, p, sd, G = boot(d[mask], long.loc[mask, 'gid'])
        v = res['looks'][name]
        add(f'look_{name}_n', int(mask.sum()) == v['n'], int(mask.sum()))
        add(f'look_{name}_effect', abs(est - v['delta_brier']) < 1e-12,
            f'{est:.9f} vs {v["delta_brier"]:.9f}')
        add(f'look_{name}_ci', abs(ci[0] - v['delta_brier_ci'][0]) < 1e-12
            and abs(ci[1] - v['delta_brier_ci'][1]) < 1e-12)
        add(f'look_{name}_p', abs(p - v['p_norm']) < 1e-9, p)
        add(f'look_{name}_games', G == v['n_games'])

    # brier/logloss means pooled
    def ll(p, yy):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return float(-np.mean(yy * np.log(p) + (1 - yy) * np.log(1 - p)))
    v = res['looks']['nb_vs_proxy_all_alt_dBrier']
    add('pooled_brier_nb', abs(float(np.mean((long['p_nb'] - y) ** 2)) - v['brier_nb']) < 1e-12)
    add('pooled_brier_proxy', abs(float(np.mean((long['proxy'] - y) ** 2)) - v['brier_proxy']) < 1e-12)
    add('pooled_brier_prior', abs(float(np.mean((long['prior'] - y) ** 2)) - v['brier_prior']) < 1e-12)
    add('pooled_ll_nb', abs(ll(long['p_nb'].to_numpy(), y) - v['ll_nb']) < 1e-10)
    add('pooled_ll_proxy', abs(ll(long['proxy'].to_numpy(), y) - v['ll_proxy']) < 1e-10)
    add('pooled_ll_prior', abs(ll(long['prior'].to_numpy(), y) - v['ll_prior']) < 1e-10)
    add('pooled_mean_nb', abs(float(long['p_nb'].mean()) - v['mean_nb']) < 1e-12)
    add('pooled_mean_proxy', abs(float(long['proxy'].mean()) - v['mean_proxy']) < 1e-12)
    add('pooled_hit', abs(float(y.mean()) - v['hit']) < 1e-12)

    # descriptive calibration bands
    for band, val in res['cal_bands'].items():
        lo_s, hi_s = band.split('_')
        lo, hi = float(lo_s), float(hi_s)
        m = (long['p_nb'].to_numpy() >= lo) & (long['p_nb'].to_numpy() < hi)
        add(f'cal_band_{band}_n', int(m.sum()) == val['n'], int(m.sum()))
        add(f'cal_band_{band}_hit', abs(float(long.loc[m, 'y'].mean()) - val['hit']) < 1e-9)
        add(f'cal_band_{band}_nb', abs(float(long.loc[m, 'p_nb'].mean()) - val['mean_nb']) < 1e-9)

    # row-equal-weight sensitivity
    eq = long.groupby(['gid', 'pid', 'market', 'side', 'fold'], sort=False).agg(
        y=('y', 'mean'), p_nb=('p_nb', 'mean'),
        proxy=('proxy', 'mean'), prior=('prior', 'mean')).reset_index()
    add('row_equal_n', len(eq) == res['row_equal_weight']['n_rows']
        == 94080, len(eq))
    deq = (eq['p_nb'] - eq['y']) ** 2 - (eq['proxy'] - eq['y']) ** 2
    est, ci, p, sd, G = boot(deq.to_numpy(), eq['gid'].to_numpy())
    v2 = res['row_equal_weight']
    add('row_equal_effect', abs(est - v2['delta_brier_vs_proxy']) < 1e-12)
    add('row_equal_ci', abs(ci[0] - v2['ci'][0]) < 1e-12
        and abs(ci[1] - v2['ci'][1]) < 1e-12)
    add('row_equal_p', abs(p - v2['p_norm']) < 1e-9)

    # ledger: 3 looks registered under sample id
    ledger_rows = []
    with open(ROOT / 'research' / 'model_continuous' / 'LOOK_LEDGER.jsonl') as f:
        for line in f:
            r = json.loads(line)
            if r['sample_id'] == SAMPLE_ID:
                ledger_rows.append(r)
    add('ledger_3_looks', len(ledger_rows) == 3, len(ledger_rows))
    add('ledger_rounds_536', all(str(r['round']) == '536' for r in ledger_rows))
    add('no_promotion_fields', res['promotions'] == 0
        and res['real_kalshi_comparisons'] == 0 and res['held_out_oos'] == 0)

    n_pass = sum(c['ok'] for c in checks)
    out = dict(n_checks=len(checks), n_pass=n_pass,
               n_fail=len(checks) - n_pass, checks=checks)
    with open(OUT / 'verification.json', 'w') as f:
        json.dump(out, f, indent=2)
    print(f'verification: {n_pass}/{len(checks)} PASS')
    if n_pass != len(checks):
        sys.exit(1)


if __name__ == '__main__':
    main()
