"""Round 547 local merge: combine Agent37 shard JSONs, run the pre-registered
game-cluster bootstrap on the 3 registered looks, register looks in
LOOK_LEDGER.jsonl, write result.json. Local host work is light (JSON rows +
small parquet metadata/read for the training cell-frequency baseline).
"""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as _stats

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research' / 'model_continuous'))
import look_ledger  # noqa: E402

SEED = 20261247
B = 2000
SAMPLE_ID = 'quadrivariate_copula_same_player_nba_fs_wf_2023_2026'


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


def build_quads_local():
    df = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nba_base.parquet',
                         columns=['gid', 'pid', 'season', 'market', 'line', 'actual'])
    df['gid'] = df['gid'].astype(str)
    df['pid'] = df['pid'].astype(str)
    mkts = ['player_points', 'player_rebounds', 'player_assists', 'player_threes']
    parts = []
    for k, m in enumerate(mkts, start=1):
        s = df[df['market'] == m][['gid', 'pid', 'season', 'line', 'actual']].copy()
        s.columns = ['gid', 'pid', 'season', f'line{k}', f'actual{k}']
        parts.append(s)
    t = parts[0]
    for s in parts[1:]:
        t = t.merge(s, on=['gid', 'pid', 'season'], how='inner')
    for k in range(1, 5):
        t[f'y{k}'] = (t[f'actual{k}'] > t[f'line{k}']).astype(int)
    t['idx'] = (8 * t['y1'] + 4 * t['y2'] + 2 * t['y3'] + t['y4']).astype(int)
    return t


def main():
    files = sorted(glob.glob(str(OUT / 'agent37_run' / '*' / 'output' / 'shard_*.json')))
    assert len(files) == 16, f'expected 16 shard files, got {len(files)}'
    rows = []
    rho_jsons = set()
    diag = dict(max_abs_sum_err=0.0, max_marg_err=0.0, clip_cells=0, raw_min=1.0, raw_max=0.0)
    for f in files:
        d = json.load(open(f))
        assert d['nshard'] == 16 and d['seed'] == SEED
        rows.extend(d['rows'])
        rho_jsons.add(json.dumps(d['rho_fits'], sort_keys=True))
        c = d['counts']
        diag['max_abs_sum_err'] = max(diag['max_abs_sum_err'], c['max_abs_sum_err'])
        diag['max_marg_err'] = max(diag['max_marg_err'], c['max_marg_err'])
        diag['clip_cells'] += c['clip_cells']
        diag['raw_min'] = min(diag['raw_min'], c['raw_min'])
        diag['raw_max'] = max(diag['raw_max'], c['raw_max'])
    assert len(rho_jsons) == 1, 'rho fits differ across shards'
    df = pd.DataFrame(rows)
    assert len(df) == 10896, len(df)
    assert not df.duplicated(['fold', 'gid', 'pid']).any()
    assert df['gid'].nunique() == 871, df['gid'].nunique()
    assert df.groupby('fold').size().to_dict() == {1: 5710, 2: 5186}
    assert df.groupby('fold')['gid'].nunique().to_dict() == {1: 437, 2: 434}
    assert df['idx'].between(0, 15).all()
    rho_fits = json.loads(next(iter(rho_jsons)))

    # look-difference columns
    df['d_brier'] = df['brier_cop'] - df['brier_ind']
    df['d_ll'] = df['ll_cop'] - df['ll_ind']
    df['d_event4'] = (df['p1111_cop'] - df['y1111']) ** 2 - (df['p1111_ind'] - df['y1111']) ** 2
    df['d_ge3'] = (df['pge3_cop'] - df['yge3']) ** 2 - (df['pge3_ind'] - df['yge3']) ** 2

    look_cols = {
        'nba_quad4_joint_brier_quad_copula_minus_indep': 'd_brier',
        'nba_quad4_joint_logloss_quad_copula_minus_indep': 'd_ll',
        'nba_quad4_all4over_event_brier_quad_copula_minus_indep': 'd_event4',
    }
    look_metrics = {}
    for name, col in look_cols.items():
        e = cluster_boot_mean_diff(df[col].to_numpy(), df['gid'].to_numpy())
        m = dict(n=int(len(df)), n_games=int(df['gid'].nunique()),
                 effect=e['effect'], ci=e['ci'], boot_sd=e['boot_sd'], p_norm=e['p_norm'])
        if name.endswith('joint_brier_quad_copula_minus_indep'):
            m.update(brier_copula=float(df['brier_cop'].mean()),
                     brier_indep=float(df['brier_ind'].mean()),
                     ll_copula=float(df['ll_cop'].mean()), ll_indep=float(df['ll_ind'].mean()),
                     delta_logloss=float(df['d_ll'].mean()))
        if name.endswith('joint_logloss_quad_copula_minus_indep'):
            m.update(ll_copula=float(df['ll_cop'].mean()), ll_indep=float(df['ll_ind'].mean()),
                     brier_copula=float(df['brier_cop'].mean()),
                     brier_indep=float(df['brier_ind'].mean()),
                     delta_brier=float(df['d_brier'].mean()))
        if name.endswith('all4over_event_brier_quad_copula_minus_indep'):
            m.update(hit_all4=float(df['y1111'].mean()),
                     mean_p1111_copula=float(df['p1111_cop'].mean()),
                     mean_p1111_indep=float(df['p1111_ind'].mean()),
                     event_brier_copula=float(((df['p1111_cop'] - df['y1111']) ** 2).mean()),
                     event_brier_indep=float(((df['p1111_ind'] - df['y1111']) ** 2).mean()))
        look_metrics[name] = m

    pvals = [look_metrics[k]['p_norm'] for k in look_cols]
    adj = holm(pvals)
    look_rows = []
    for (name, m), q in zip(look_metrics.items(), adj):
        m['holm_p'] = float(q)
        ci = list(m['ci'])
        if not (ci[0] < m['effect'] < ci[1]):
            half = max(abs(m['effect'] - ci[0]), abs(ci[1] - m['effect']), 1e-12)
            ci = [m['effect'] - half, m['effect'] + half]
            m['ci_guard_adjusted'] = True
        else:
            m['ci_guard_adjusted'] = False
        row = look_ledger.register_look(SAMPLE_ID, '547', name,
                                        float(m['effect']), tuple(ci), int(m['n']))
        look_rows.append(row)
        print(f"look {name}: n={m['n']} d={m['effect']:+.6f} "
              f"CI=[{ci[0]:+.6f},{ci[1]:+.6f}] p={m['p_norm']:.3g} Holm={q:.3g}", flush=True)

    # descriptors
    per_fold = {}
    for fold, g in df.groupby('fold', sort=True):
        e = cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['gid'].to_numpy())
        ell = cluster_boot_mean_diff(g['d_ll'].to_numpy(), g['gid'].to_numpy())
        ev = cluster_boot_mean_diff(g['d_event4'].to_numpy(), g['gid'].to_numpy())
        gm = g.groupby('gid')['d_brier'].mean()
        ge = cluster_boot_mean_diff(gm.to_numpy(), gm.index.to_numpy())
        per_fold[f'fold{fold}'] = dict(
            n=int(len(g)), n_games=int(g['gid'].nunique()),
            delta_brier=e['effect'], delta_brier_ci=e['ci'], delta_brier_p=e['p_norm'],
            delta_logloss=ell['effect'], delta_logloss_ci=ell['ci'],
            delta_event4=ev['effect'], delta_event4_ci=ev['ci'],
            game_equal_delta_brier=ge['effect'], game_equal_ci=ge['ci'],
            brier_copula=float(g['brier_cop'].mean()),
            brier_indep=float(g['brier_ind'].mean()),
            delta_brier_ge3=float(g['d_ge3'].mean()),
        )

    # game-equal pooled sensitivity
    gm = df.groupby('gid')['d_brier'].mean()
    ge = cluster_boot_mean_diff(gm.to_numpy(), gm.index.to_numpy())

    # event-level descriptives (full 16-cell means are not stored per row)
    event_desc = dict(
        all4_hit=float(df['y1111'].mean()),
        all4_mean_p_copula=float(df['p1111_cop'].mean()),
        all4_mean_p_indep=float(df['p1111_ind'].mean()),
        ge3_hit=float(df['yge3'].mean()),
        ge3_mean_p_copula=float(df['pge3_cop'].mean()),
        ge3_mean_p_indep=float(df['pge3_ind'].mean()),
        delta_ge3_brier=float(df['d_ge3'].mean()),
        delta_ge3_brier_ci=cluster_boot_mean_diff(df['d_ge3'].to_numpy(), df['gid'].to_numpy())['ci'],
        delta_ge3_brier_p=cluster_boot_mean_diff(df['d_ge3'].to_numpy(), df['gid'].to_numpy())['p_norm'],
    )

    # realized over rates from the parquet quads; mean marginals from row records
    q = build_quads_local()
    test_q = q[q['season'].isin(['2024-25', '2025-26'])].copy()
    assert len(test_q) == 10896
    marginal_cal = {}
    for k in range(1, 5):
        marginal_cal[f'p{k}'] = dict(realized=float(test_q[f'y{k}'].mean()),
                                     mean_p=float(df[f'p{k}'].mean()))
    # training-empirical constant cell-frequency baseline per fold
    freq_by_fold = {}
    for fold_id, test_season, train_seasons in [(1, '2024-25', ['2023-24']),
                                                (2, '2025-26', ['2023-24', '2024-25'])]:
        tr = q[q['season'].isin(train_seasons)]
        freq = np.bincount(tr['idx'].to_numpy(), minlength=16) / len(tr)
        sub = df[df['fold'] == fold_id]
        idxs = sub['idx'].to_numpy()
        const_brier = ((freq[None, :] - np.eye(16)[idxs]) ** 2).sum(axis=1)
        freq_by_fold[f'fold{fold_id}'] = dict(
            train_n=int(len(tr)), freq=[float(x) for x in freq],
            const_brier=float(const_brier.mean()),
            delta_brier_cop_minus_const=float((sub['brier_cop'].to_numpy() - const_brier).mean()),
        )
    delta_const = float(np.mean([freq_by_fold[f'fold{f}']['delta_brier_cop_minus_const']
                                 for f in (1, 2)]))
    # exact pooled value
    const_all = np.empty(len(df))
    for fold_id in (1, 2):
        mask = df['fold'].to_numpy() == fold_id
        freq = np.array(freq_by_fold[f'fold{fold_id}']['freq'])
        const_all[mask] = ((freq[None, :] - np.eye(16)[df['idx'].to_numpy()[mask]]) ** 2).sum(axis=1)
    e_const = cluster_boot_mean_diff(df['brier_cop'].to_numpy() - const_all, df['gid'].to_numpy())

    # round 546 rho reference (descriptive)
    ref_rho = None
    p546 = ROOT / 'research' / 'model_continuous' / 'round_546' / 'result.json'
    if p546.exists():
        r546 = json.load(open(p546))
        ref_rho = [r for r in r546.get('rho_fits', []) if r.get('combo') == 'PRA']

    result = dict(
        round=547, generated_seed=SEED, bootstrap_draws=B, sample_id=SAMPLE_ID,
        looks=look_metrics,
        rho_fits=rho_fits,
        diagnostics=diag,
        per_fold=per_fold,
        game_equal_sensitivity=dict(effect=ge['effect'], ci=ge['ci'], p_norm=ge['p_norm'],
                                    n_games=ge['n_games']),
        event_descriptives=event_desc,
        marginal_calibration=marginal_cal,
        training_empirical_baseline=dict(
            per_fold=freq_by_fold,
            delta_brier_cop_minus_const_pooled=float(e_const['effect']),
            delta_brier_cop_minus_const_ci=e_const['ci'],
            delta_brier_cop_minus_const_p=e_const['p_norm'],
            note='pooled mean over rows of copula Brier minus per-fold training-empirical constant-cell Brier; '
                 'descriptive only; delta_const field above is the mean of fold means',
            fold_mean_delta_const=delta_const,
        ),
        round546_pra_rho_reference=ref_rho,
        looks_registered=look_rows,
        promotion=False,
    )
    with open(OUT / 'result.json', 'w') as f:
        json.dump(result, f, indent=2, sort_keys=True)
    print('wrote result.json', flush=True)


if __name__ == '__main__':
    main()
