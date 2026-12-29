"""Round 548 local merge: combine Agent37 shard JSONs, run pre-registered
game-cluster bootstrap on the 3 registered looks, register looks in
LOOK_LEDGER.jsonl, write result.json.  Light local work (JSON rows only; no
parquet reads).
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

SEED = 20261248
B = 2000
SAMPLE_ID = 'conditional_copula_same_player_fs_wf_2023_2026'

SPEC = {
    'nba_pts_x_3pm_biv': dict(
        kind='pair', look='nba_pts_x_3pm_biv_joint_brier_cond_minus_const',
        test_rows=11470, test_games=872,
        folds={1: (5897, 438), 2: (5573, 434)},
        label='NBA points x threes same-player pair'),
    'nba_pra_trivar': dict(
        kind='triple', look='nba_pra_trivar_joint_brier_cond_minus_const',
        test_rows=11957, test_games=872,
        folds={1: (6252, 437), 2: (5705, 435)},
        label='NBA PRA same-player triple'),
    'nfl_rec_x_recyds_biv': dict(
        kind='pair', look='nfl_rec_x_recyds_biv_joint_brier_cond_minus_const',
        test_rows=4506, test_games=388,
        folds={1: (2151, 193), 2: (2355, 195)},
        label='NFL receptions x receiving-yards same-player pair'),
}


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


def main():
    files = sorted(glob.glob(str(OUT / 'agent37_run' / '*' / 'output' / 'shard_*.json')))
    assert len(files) == 16, f'expected 16 shard files, got {len(files)}'
    all_rows = {k: [] for k in SPEC}
    fits_jsons = {k: set() for k in SPEC}
    diag = {k: dict(clip_cells=0, max_sum_err=0.0, max_marg_err=0.0,
                    repairs=0, max_repair_k=0, raw_min_eig_rows=[],
                    shards=0, selftest=False) for k in SPEC}
    for f in files:
        d = json.load(open(f))
        assert d['nshard'] == 16 and d['seed'] == SEED
        assert not d['selftest']
        for look in SPEC:
            all_rows[look].extend(d['rows'][look])
            fits_jsons[look].add(json.dumps(d['fits'][look], sort_keys=True))
            c = d['diag'][look]
            dg = diag[look]
            dg['clip_cells'] += int(c['clip_cells'])
            dg['max_sum_err'] = max(dg['max_sum_err'], float(c['max_sum_err']))
            dg['max_marg_err'] = max(dg['max_marg_err'], float(c['max_marg_err']))
            dg['repairs'] += int(c['repairs'])
            dg['max_repair_k'] = max(dg['max_repair_k'], int(c.get('max_repair_k', 0)))
            dg['shards'] += 1
    for look in SPEC:
        assert len(fits_jsons[look]) == 1, f'fits differ across shards for {look}'
    fits = {look: json.loads(next(iter(fits_jsons[look]))) for look in SPEC}

    look_metrics = {}
    desc = {}
    for look, sp in SPEC.items():
        df = pd.DataFrame(all_rows[look])
        assert len(df) == sp['test_rows'], (look, len(df))
        assert df['gid'].nunique() == sp['test_games'], (look, df['gid'].nunique())
        assert not df.duplicated(['fold', 'gid', 'pid']).any()
        for fold, (nr, ng) in sp['folds'].items():
            g = df[df['fold'] == fold]
            assert len(g) == nr, (look, fold, len(g))
            assert g['gid'].nunique() == ng, (look, fold, g['gid'].nunique())
        df['d_brier'] = df['brier_cond'] - df['brier_const']
        df['d_ll'] = df['ll_cond'] - df['ll_const']

        e = cluster_boot_mean_diff(df['d_brier'].to_numpy(), df['gid'].to_numpy())
        m = dict(n=int(len(df)), n_games=int(df['gid'].nunique()),
                 effect=e['effect'], ci=e['ci'], boot_sd=e['boot_sd'],
                 p_norm=e['p_norm'],
                 brier_cond=float(df['brier_cond'].mean()),
                 brier_const=float(df['brier_const'].mean()),
                 delta_logloss=float(df['d_ll'].mean()))
        look_metrics[sp['look']] = m

        per_fold = {}
        for fold in sorted(sp['folds']):
            g = df[df['fold'] == fold]
            eb = cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['gid'].to_numpy())
            el = cluster_boot_mean_diff(g['d_ll'].to_numpy(), g['gid'].to_numpy())
            gm = g.groupby('gid')['d_brier'].mean()
            eg = cluster_boot_mean_diff(gm.to_numpy(), gm.index.to_numpy())
            per_fold[f'fold{fold}'] = dict(
                n=int(len(g)), n_games=int(g['gid'].nunique()),
                delta_brier=eb['effect'], delta_brier_ci=eb['ci'],
                delta_brier_p=eb['p_norm'],
                delta_logloss=el['effect'], delta_logloss_ci=el['ci'],
                delta_logloss_p=el['p_norm'],
                game_equal_delta_brier=eg['effect'], game_equal_ci=eg['ci'],
                brier_cond=float(g['brier_cond'].mean()),
                brier_const=float(g['brier_const'].mean()),
            )
        gm = df.groupby('gid')['d_brier'].mean()
        ge = cluster_boot_mean_diff(gm.to_numpy(), gm.index.to_numpy())
        el_all = cluster_boot_mean_diff(df['d_ll'].to_numpy(), df['gid'].to_numpy())
        marg = {}
        n_mk = 3 if sp['kind'] == 'triple' else 2
        for k in range(1, n_mk + 1):
            marg[f'p{k}'] = dict(realized=float(df[f'y{k}'].mean()),
                                 mean_p=float(df[f'p{k}'].mean()))
        rho_desc = {}
        for fold, fdict in fits[look].items():
            key = f'fold{fold}'
            if sp['kind'] == 'pair':
                b0, b1 = fdict['beta0'], fdict['beta1']
                rho_desc[key] = dict(
                    rho_const=fdict['rho_const'],
                    beta0=b0, beta1=b1,
                    rho_at_z_m2=float(np.tanh(b0 + b1 * -2.0)),
                    rho_at_z_0=float(np.tanh(b0)),
                    rho_at_z_p2=float(np.tanh(b0 + b1 * 2.0)),
                    train_n=fdict['train_n'], test_n=fdict['test_n'],
                    cov_mean=fdict['cov_mean'], cov_sd=fdict['cov_sd'],
                    cond_success=fdict['cond_success'],
                )
            else:
                rho_desc[key] = dict(
                    rho12_const=fdict['rho12_const'],
                    rho13_const=fdict['rho13_const'],
                    rho23_const=fdict['rho23_const'],
                    beta0_12=fdict['beta0_12'], beta1_12=fdict['beta1_12'],
                    beta0_13=fdict['beta0_13'], beta1_13=fdict['beta1_13'],
                    beta0_23=fdict['beta0_23'], beta1_23=fdict['beta1_23'],
                    rho12_at_z0=float(np.tanh(fdict['beta0_12'])),
                    rho13_at_z0=float(np.tanh(fdict['beta0_13'])),
                    rho23_at_z0=float(np.tanh(fdict['beta0_23'])),
                    rho12_at_z_p2=float(np.tanh(fdict['beta0_12'] + 2 * fdict['beta1_12'])),
                    rho13_at_z_p2=float(np.tanh(fdict['beta0_13'] + 2 * fdict['beta1_13'])),
                    rho23_at_z_p2=float(np.tanh(fdict['beta0_23'] + 2 * fdict['beta1_23'])),
                    const_raw_min_eig=fdict['const_raw_min_eig'],
                    const_projected=fdict['const_projected'],
                    train_n=fdict['train_n'], test_n=fdict['test_n'],
                    cov_mean=fdict['cov_mean'], cov_sd=fdict['cov_sd'],
                    cond_success_12=fdict['cond_success_12'],
                    cond_success_13=fdict['cond_success_13'],
                    cond_success_23=fdict['cond_success_23'],
                )
        desc[look] = dict(
            label=sp['label'],
            per_fold=per_fold,
            game_equal_sensitivity=dict(effect=ge['effect'], ci=ge['ci'],
                                        p_norm=ge['p_norm'], n_games=ge['n_games']),
            delta_logloss_all=dict(effect=el_all['effect'], ci=el_all['ci'],
                                   p_norm=el_all['p_norm'],
                                   ll_cond=float(df['ll_cond'].mean()),
                                   ll_const=float(df['ll_const'].mean())),
            marginal_calibration=marg,
            rho_by_fold=rho_desc,
        )

    pvals = [look_metrics[look_metrics_key]['p_norm'] for look_metrics_key in look_metrics]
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
        row = look_ledger.register_look(SAMPLE_ID, '548', name,
                                        float(m['effect']), tuple(ci), int(m['n']))
        m['registered_ci'] = ci
        look_rows.append(row)
        print(f"look {name}: n={m['n']} d={m['effect']:+.6f} "
              f"CI=[{ci[0]:+.6f},{ci[1]:+.6f}] p={m['p_norm']:.3g} Holm={q:.3g}",
              flush=True)

    # optional reference to round 546 PRA constant rho on the same training rows
    ref546 = None
    p546 = ROOT / 'research' / 'model_continuous' / 'round_546' / 'result.json'
    if p546.exists():
        r546 = json.load(open(p546))
        ref546 = [r for r in r546.get('rho_fits', []) if r.get('combo') == 'PRA']

    result = dict(
        round=548, generated_seed=SEED, bootstrap_draws=B, sample_id=SAMPLE_ID,
        looks=look_metrics,
        fits=fits,
        diagnostics=diag,
        descriptives=desc,
        round546_pra_rho_reference=ref546,
        looks_registered=look_rows,
        promotion=False,
    )
    with open(OUT / 'result.json', 'w') as f:
        json.dump(result, f, indent=2, sort_keys=True)
    print('wrote result.json', flush=True)


if __name__ == '__main__':
    main()
