"""Verification for round 548 (covariate-conditional same-player copula).

Lightweight local verifier: reads result.json + shard JSONs + small parquet
columns; checks counts, fold splits, arithmetic, deterministic bootstrap and
Holm reproduction, look-ledger rows, constant-fit reproduction vs round 546,
diagnostics bounds, and high-precision spot recomputation of joint cell
scores for deterministic sample rows.  Writes verification.json.
"""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import ndtri

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import look_ledger  # noqa: E402

CHECKS = []


def chk(name, cond, detail=None):
    CHECKS.append({'name': name, 'pass': bool(cond),
                   'detail': None if detail is None else str(detail)})
    if not cond:
        print('FAIL:', name, detail, flush=True)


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


def cluster_boot_mean_diff(diff, cluster, B=2000, seed=20261248):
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
    p_norm = float(2 * stats.norm.sf(abs(est) / sd)) if sd > 0 else 1.0
    return dict(effect=est, ci=[float(lo), float(hi)], boot_sd=sd,
                p_norm=p_norm, n_games=int(G))


def bvnorm_cdf_hp(h, k, rho, XI, WI):
    from scipy.special import ndtr
    h = np.asarray(h, float)
    k = np.asarray(k, float)
    r = np.asarray(rho, float)
    shape = np.broadcast_shapes(h.shape, k.shape, r.shape)
    hb = np.broadcast_to(h, shape).ravel()
    kb = np.broadcast_to(k, shape).ravel()
    rb = np.broadcast_to(r, shape).ravel()
    base = ndtr(hb) * ndtr(kb)
    t = 0.5 * rb[:, None] * (XI[None, :] + 1.0)
    w = 0.5 * rb[:, None] * WI[None, :]
    denom = 1.0 - t * t
    expo = -(hb[:, None] ** 2 - 2.0 * hb[:, None] * kb[:, None] * t
             + kb[:, None] ** 2) / (2.0 * denom)
    f = np.exp(expo) / (2.0 * np.pi * np.sqrt(denom))
    out = base + (f * w).sum(axis=1)
    return out.reshape(shape)


def bv_cells(pa, pb, rho, XI, WI):
    from scipy.special import ndtr
    pa = np.clip(np.asarray(pa, float), 1e-9, 1 - 1e-9)
    pb = np.clip(np.asarray(pb, float), 1e-9, 1 - 1e-9)
    ta, tb = -ndtri(pa), -ndtri(pb)
    B = bvnorm_cdf_hp(ta, tb, rho, XI, WI)
    p11 = np.clip(pa + pb - 1.0 + B, np.maximum(0.0, pa + pb - 1.0), np.minimum(pa, pb))
    p10 = pa - p11
    p01 = pb - p11
    p00 = 1.0 - pa - pb + p11
    return np.stack([p11, p10, p01, p00], axis=1)


def build_cohorts():
    d = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nba_base.parquet',
                        columns=['gid', 'pid', 'season', 'market', 'line',
                                 'nv_over', 'actual', 'over'])
    d = d.dropna(subset=['line', 'nv_over', 'actual'])
    d = d[(d['nv_over'] > 0) & (d['nv_over'] < 1)].copy()
    d['gid'] = d['gid'].astype(str)
    d['pid'] = d['pid'].astype(str)
    nba_dup = int(d.duplicated(['gid', 'pid', 'market']).sum())
    nba_ties = int((d['actual'] == d['line']).sum())
    nba_over_bad = int(((d['actual'] > d['line']).astype(int) != d['over'].astype(int)).sum())

    def comb(mkts):
        parts = []
        for k, m in enumerate(mkts, start=1):
            s = d[d['market'] == m][['gid', 'pid', 'season', 'line', 'nv_over',
                                     'actual']].copy()
            s.columns = ['gid', 'pid', 'season', f'line{k}', f'p{k}', f'actual{k}']
            parts.append(s)
        t = parts[0]
        for s in parts[1:]:
            t = t.merge(s, on=['gid', 'pid', 'season'], how='inner')
        for k in range(1, len(mkts) + 1):
            t[f'y{k}'] = (t[f'actual{k}'] > t[f'line{k}']).astype(int)
        return t.sort_values(['season', 'gid', 'pid']).reset_index(drop=True)

    nba_pair = comb(['player_points', 'player_threes'])
    nba_triple = comb(['player_points', 'player_rebounds', 'player_assists'])

    n = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nfl_contracts_features.parquet',
                        columns=['gid', 'pid', 'season', 'market', 'line',
                                 'modal', 'market_p', 'actual', 'y'])
    n = n[n['modal'] == True].copy()
    n = n.dropna(subset=['line', 'market_p', 'actual'])
    n = n[(n['market_p'] > 0) & (n['market_p'] < 1)].copy()
    n['gid'] = n['gid'].astype(str)
    n['pid'] = n['pid'].astype(str)
    n['season'] = n['season'].astype(int)
    nfl_dup = int(n.duplicated(['gid', 'pid', 'market']).sum())
    nfl_ties = int((n['actual'] == n['line']).sum())
    nfl_y_bad = int(((n['actual'] > n['line']).astype(int) != n['y'].astype(int)).sum())
    parts = []
    for k, m in enumerate(['player_receptions', 'player_reception_yds'], start=1):
        s = n[n['market'] == m][['gid', 'pid', 'season', 'line', 'market_p',
                                 'actual']].copy()
        s.columns = ['gid', 'pid', 'season', f'line{k}', f'p{k}', f'actual{k}']
        parts.append(s)
    t = parts[0].merge(parts[1], on=['gid', 'pid', 'season'], how='inner')
    for k in (1, 2):
        t[f'y{k}'] = (t[f'actual{k}'] > t[f'line{k}']).astype(int)
    nfl_pair = t.sort_values(['season', 'gid', 'pid']).reset_index(drop=True)
    pre = dict(nba_dup=nba_dup, nba_ties=nba_ties, nba_over_bad=nba_over_bad,
               nfl_dup=nfl_dup, nfl_ties=nfl_ties, nfl_y_bad=nfl_y_bad)
    return nba_pair, nba_triple, nfl_pair, pre


def main():
    res = json.load(open(HERE / 'result.json'))
    fits = res['fits']
    looks = res['looks']
    diag = res['diagnostics']
    SAMPLE_ID = 'conditional_copula_same_player_fs_wf_2023_2026'

    chk('round==548', res['round'] == 548)
    chk('seed==20261248', res['generated_seed'] == 20261248)
    chk('bootstrap_draws==2000', res['bootstrap_draws'] == 2000)
    chk('sample_id', res['sample_id'] == SAMPLE_ID)
    chk('no promotion', res['promotion'] is False)

    # ledger
    chk('ledger 3 looks', look_ledger.look_count(SAMPLE_ID) == 3,
        look_ledger.look_count(SAMPLE_ID))
    chk('is_closed 3/3', look_ledger.is_closed(SAMPLE_ID))
    reg = res['looks_registered']
    chk('3 registered rows', len(reg) == 3, len(reg))
    for r in reg:
        chk(f"reg sample {r['variant']}", r['sample_id'] == SAMPLE_ID and r['round'] == '548')
        chk(f"reg ci contains effect {r['variant']}", r['ci'][0] < r['effect'] < r['ci'][1])

    # shards -> merged rows
    files = sorted(glob.glob(str(HERE / 'agent37_run' / '*' / 'output' / 'shard_*.json')))
    chk('16 shard files', len(files) == 16, len(files))
    merged = {k: [] for k in ['nba_pts_x_3pm_biv', 'nba_pra_trivar', 'nfl_rec_x_recyds_biv']}
    fitsets = {k: set() for k in merged}
    shard_idx_seen = set()
    diag_sum = {k: dict(clip=0, repairs=0) for k in merged}
    diag_max = {k: dict(sum_err=0.0, marg_err=0.0, mk=0) for k in merged}
    for f in files:
        d = json.load(open(f))
        chk(f'shard seed {Path(f).name}', d['seed'] == 20261248)
        shard_idx_seen.add(int(d['shard']))
        for k in merged:
            merged[k].extend(d['rows'][k])
            fitsets[k].add(json.dumps(d['fits'][k], sort_keys=True))
            diag_sum[k]['clip'] += int(d['diag'][k]['clip_cells'])
            diag_sum[k]['repairs'] += int(d['diag'][k]['repairs'])
            diag_max[k]['sum_err'] = max(diag_max[k]['sum_err'], float(d['diag'][k]['max_sum_err']))
            diag_max[k]['marg_err'] = max(diag_max[k]['marg_err'], float(d['diag'][k]['max_marg_err']))
            diag_max[k]['mk'] = max(diag_max[k]['mk'], int(d['diag'][k].get('max_repair_k', 0)))
    chk('shard indices 0..15', shard_idx_seen == set(range(16)))
    for k in merged:
        chk(f'fits identical across shards {k}', len(fitsets[k]) == 1)

    exp = {
        'nba_pts_x_3pm_biv': dict(n=11470, g=872, folds={1: (5897, 438), 2: (5573, 434)},
                                  look='nba_pts_x_3pm_biv_joint_brier_cond_minus_const'),
        'nba_pra_trivar': dict(n=11957, g=872, folds={1: (6252, 437), 2: (5705, 435)},
                               look='nba_pra_trivar_joint_brier_cond_minus_const'),
        'nfl_rec_x_recyds_biv': dict(n=4506, g=388, folds={1: (2151, 193), 2: (2355, 195)},
                                     look='nfl_rec_x_recyds_biv_joint_brier_cond_minus_const'),
    }
    recomputed = {}
    for k, sp in exp.items():
        df = pd.DataFrame(merged[k])
        chk(f'{k} rows={sp["n"]}', len(df) == sp['n'], len(df))
        chk(f'{k} games={sp["g"]}', df['gid'].nunique() == sp['g'], df['gid'].nunique())
        chk(f'{k} no dup', not df.duplicated(['fold', 'gid', 'pid']).any())
        chk(f'{k} no NaN', int(df.isna().sum().sum()) == 0, int(df.isna().sum().sum()))
        for fold, (nr, ng) in sp['folds'].items():
            g = df[df['fold'] == fold]
            chk(f'{k} fold{fold} rows', len(g) == nr, len(g))
            chk(f'{k} fold{fold} games', g['gid'].nunique() == ng, g['gid'].nunique())
        df['d_brier'] = df['brier_cond'] - df['brier_const']
        df['d_ll'] = df['ll_cond'] - df['ll_const']
        m = looks[sp['look']]
        chk(f'{k} look n', m['n'] == sp['n'])
        chk(f'{k} look n_games', m['n_games'] == sp['g'])
        chk(f'{k} effect==mean d_brier', abs(m['effect'] - float(df['d_brier'].mean())) < 1e-10,
            (m['effect'], float(df['d_brier'].mean())))
        chk(f'{k} brier_cond mean', abs(m['brier_cond'] - float(df['brier_cond'].mean())) < 1e-10)
        chk(f'{k} brier_const mean', abs(m['brier_const'] - float(df['brier_const'].mean())) < 1e-10)
        chk(f'{k} delta_ll mean', abs(m['delta_logloss'] - float(df['d_ll'].mean())) < 1e-10)
        b = cluster_boot_mean_diff(df['d_brier'].to_numpy(), df['gid'].to_numpy())
        chk(f'{k} boot effect repro', abs(b['effect'] - m['effect']) < 1e-12)
        chk(f'{k} boot ci repro', abs(b['ci'][0] - m['ci'][0]) < 1e-9 and abs(b['ci'][1] - m['ci'][1]) < 1e-9,
            (b['ci'], m['ci']))
        chk(f'{k} boot p repro', abs(b['p_norm'] - m['p_norm']) < 1e-9)
        chk(f'{k} ci contains effect', m['ci'][0] < m['effect'] < m['ci'][1])
        chk(f'{k} diag clip', diag[k]['clip_cells'] == diag_sum[k]['clip'])
        chk(f'{k} diag repairs', diag[k]['repairs'] == diag_sum[k]['repairs'])
        chk(f'{k} diag sum_err', abs(diag[k]['max_sum_err'] - diag_max[k]['sum_err']) < 1e-15)
        chk(f'{k} diag marg_err small', diag[k]['max_marg_err'] < 1e-4, diag[k]['max_marg_err'])
        chk(f'{k} diag sum_err small', diag[k]['max_sum_err'] < 1e-4, diag[k]['max_sum_err'])
        chk(f'{k} repairs <= rows', diag[k]['repairs'] <= sp['n'])
        recomputed[k] = df

    # Holm recompute
    names = [exp[k]['look'] for k in exp]
    ps = [looks[n]['p_norm'] for n in names]
    adj = holm(ps)
    for n, q in zip(names, adj):
        chk(f'holm {n}', abs(looks[n]['holm_p'] - q) < 1e-12, (looks[n]['holm_p'], q))

    # diagnostics vs known round 546 PRA constant rho reproduction
    p546 = ROOT / 'research' / 'model_continuous' / 'round_546' / 'result.json'
    if p546.exists():
        r546 = json.load(open(p546))
        ref = [r for r in r546.get('rho_fits', []) if r.get('combo') == 'PRA']
        for r in ref:
            fold = str(r['fold'])
            f = fits['nba_pra_trivar'][fold]
            chk(f'round546 rho12 repro fold{fold}', abs(f['rho12_const'] - r['rho12']) < 1e-6,
                (f['rho12_const'], r['rho12']))
            chk(f'round546 rho13 repro fold{fold}', abs(f['rho13_const'] - r['rho13']) < 1e-6,
                (f['rho13_const'], r['rho13']))
            chk(f'round546 rho23 repro fold{fold}', abs(f['rho23_const'] - r['rho23']) < 1e-6,
                (f['rho23_const'], r['rho23']))

    # parquet preflight and high-precision spot recomputation
    nba_pair, nba_triple, nfl_pair, pre = build_cohorts()
    chk('nba dup 0', pre['nba_dup'] == 0)
    chk('nba ties 0', pre['nba_ties'] == 0)
    chk('nba over consistent', pre['nba_over_bad'] == 0)
    chk('nfl dup 0', pre['nfl_dup'] == 0)
    chk('nfl ties 0', pre['nfl_ties'] == 0)
    chk('nfl y consistent', pre['nfl_y_bad'] == 0)
    chk('nba pair total 17167', len(nba_pair) == 17167, len(nba_pair))
    chk('nba triple total 18078', len(nba_triple) == 18078, len(nba_triple))
    chk('nfl pair total 6389', len(nfl_pair) == 6389, len(nfl_pair))
    chk('nba pair season overlap 0', len(set(nba_pair[nba_pair['season'] == '2024-25']['gid']) &
                                           set(nba_pair[nba_pair['season'] == '2025-26']['gid'])) == 0)
    chk('nfl pair season overlap 0', len(set(nfl_pair[nfl_pair['season'] == 2024]['gid']) &
                                         set(nfl_pair[nfl_pair['season'] == 2025]['gid'])) == 0)

    # high-precision quadrature constants
    XI, WI = np.polynomial.legendre.leggauss(192)
    # --- bivariate spot checks vs scipy mvn cdf ---
    for k, table, folds, ncov in [
        ('nba_pts_x_3pm_biv', nba_pair, [(1, '2025-26' and '2024-25'), (2, '2025-26')], 2),
        ('nfl_rec_x_recyds_biv', nfl_pair, [(1, 2024), (2, 2025)], 2)]:
        df = recomputed[k]
        for fold in (1, 2):
            sub = df[df['fold'] == fold].head(2)
            f = fits[k][str(fold)]
            for _, row in sub.iterrows():
                rho_c = float(np.tanh(f['beta0'] + f['beta1'] * row['z']))
                rho_t = f['rho_const']
                c_c = bv_cells(np.array([row['p1']]), np.array([row['p2']]),
                               np.array([rho_c]), XI, WI)[0]
                c_t = bv_cells(np.array([row['p1']]), np.array([row['p2']]),
                               np.array([rho_t]), XI, WI)[0]
                idx = 2 * (1 - int(row['y1'])) + (1 - int(row['y2']))
                brier_c = float(((c_c - np.eye(4)[idx]) ** 2).sum())
                brier_t = float(((c_t - np.eye(4)[idx]) ** 2).sum())
                ll_c = float(-np.log(np.clip(c_c[idx], 1e-6, 1 - 1e-6)))
                ll_t = float(-np.log(np.clip(c_t[idx], 1e-6, 1 - 1e-6)))
                chk(f'{k} f{fold} brier_cond hp', abs(brier_c - row['brier_cond']) < 1e-4,
                    (brier_c, row['brier_cond']))
                chk(f'{k} f{fold} brier_const hp', abs(brier_t - row['brier_const']) < 1e-4,
                    (brier_t, row['brier_const']))
                chk(f'{k} f{fold} ll_cond hp', abs(ll_c - row['ll_cond']) < 1e-3)
                chk(f'{k} f{fold} ll_const hp', abs(ll_t - row['ll_const']) < 1e-3)
                # scipy bivariate check: B = P(Z1<=t1, Z2<=t2); p11 = p1+p2-1+B
                sc_B = stats.multivariate_normal.cdf(
                    [-ndtri(np.clip(row['p1'], 1e-9, 1 - 1e-9)),
                     -ndtri(np.clip(row['p2'], 1e-9, 1 - 1e-9))],
                    mean=[0, 0], cov=[[1, rho_c], [rho_c, 1]], abseps=1e-11, maxpts=400000)
                sc = float(row['p1']) + float(row['p2']) - 1.0 + float(sc_B)
                chk(f'{k} f{fold} p11 vs scipy', abs(sc - c_c[0]) < 5e-5, (sc, c_c[0]))

    # --- trivariate spot checks vs scipy mvn cdf orthants ---
    df = recomputed['nba_pra_trivar']
    for fold in (1, 2):
        sub = df[df['fold'] == fold].head(1)
        f = fits['nba_pra_trivar'][str(fold)]
        for _, row in sub.iterrows():
            r12 = float(np.tanh(f['beta0_12'] + f['beta1_12'] * row['z']))
            r13 = float(np.tanh(f['beta0_13'] + f['beta1_13'] * row['z']))
            r23 = float(np.tanh(f['beta0_23'] + f['beta1_23'] * row['z']))
            p = np.array([row['p1'], row['p2'], row['p3']])
            t = -ndtri(np.clip(p, 1e-9, 1 - 1e-9))
            R = np.array([[1, r12, r13], [r12, 1, r23], [r13, r23, 1]])
            # 8 cells via inclusion-exclusion on the three under events U_i={Z_i<=t_i}
            def make_orth(Rmat):
                def F(subset):
                    H = np.array([t[i] if i in subset else 40.0 for i in range(3)])
                    return stats.multivariate_normal.cdf(H, mean=[0, 0, 0], cov=Rmat,
                                                         abseps=1e-9, maxpts=800000)
                return F
            F = make_orth(R)
            F123 = F({0, 1, 2})
            F12 = F({0, 1})
            F13 = F({0, 2})
            F23 = F({1, 2})
            F1, F2, F3 = F({0}), F({1}), F({2})
            c000 = F123
            c001 = F12 - F123
            c010 = F13 - F123
            c011 = F1 - F12 - F13 + F123
            c100 = F23 - F123
            c101 = F2 - F12 - F23 + F123
            c110 = F3 - F13 - F23 + F123
            c111 = 1.0 - (c000 + c001 + c010 + c011 + c100 + c101 + c110)
            cells_hp = np.array([c000, c001, c010, c011, c100, c101, c110, c111])
            idx = 4 * int(row['y1']) + 2 * int(row['y2']) + int(row['y3'])
            brier_hp = float(((cells_hp - np.eye(8)[idx]) ** 2).sum())
            ll_hp = float(-np.log(np.clip(cells_hp[idx], 1e-6, 1 - 1e-6)))
            chk(f'triva f{fold} cells sum', abs(cells_hp.sum() - 1) < 5e-5, cells_hp.sum())
            chk(f'triva f{fold} brier_cond hp', abs(brier_hp - row['brier_cond']) < 5e-4,
                (brier_hp, row['brier_cond']))
            chk(f'triva f{fold} ll_cond hp', abs(ll_hp - row['ll_cond']) < 2e-3)
            # constant-rho hp check
            r12c, r13c, r23c = f['rho12_const'], f['rho13_const'], f['rho23_const']
            Rc = np.array([[1, r12c, r13c], [r12c, 1, r23c], [r13c, r23c, 1]])
            Fc = make_orth(Rc)
            F123 = Fc({0, 1, 2})
            F12 = Fc({0, 1})
            F13 = Fc({0, 2})
            F23 = Fc({1, 2})
            F1, F2, F3 = Fc({0}), Fc({1}), Fc({2})
            c000 = F123
            c001 = F12 - F123
            c010 = F13 - F123
            c011 = F1 - F12 - F13 + F123
            c100 = F23 - F123
            c101 = F2 - F12 - F23 + F123
            c110 = F3 - F13 - F23 + F123
            c111 = 1.0 - (c000 + c001 + c010 + c011 + c100 + c101 + c110)
            cells_hpc = np.array([c000, c001, c010, c011, c100, c101, c110, c111])
            brier_hpc = float(((cells_hpc - np.eye(8)[idx]) ** 2).sum())
            chk(f'triva f{fold} brier_const hp', abs(brier_hpc - row['brier_const']) < 5e-4,
                (brier_hpc, row['brier_const']))

    ok = sum(1 for c in CHECKS if c['pass'])
    out = dict(round=548, checks=len(CHECKS), passed=ok,
               failed=[c for c in CHECKS if not c['pass']],
               all_checks=CHECKS)
    with open(HERE / 'verification.json', 'w') as f:
        json.dump(out, f, indent=2)
    print(f'VERIFY {ok}/{len(CHECKS)} PASS')
    if ok != len(CHECKS):
        sys.exit(1)


if __name__ == '__main__':
    main()
