"""Verification for round 547 (quadrivariate Gaussian copula on NBA 4-market quads).

Lightweight local verifier: reads result.json + shard JSONs + small parquet
columns, recomputes independence cells exactly, recomputes 16-cell copula
probabilities for 8 deterministic sample rows at high precision, checks look
arithmetic/Holm/ledger. Writes verification.json.
"""
import glob
import json
import math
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


def quads_from_parquet():
    df = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nba_base.parquet',
                         columns=['gid', 'pid', 'season', 'market', 'line', 'nv_over', 'actual'])
    df = df.dropna(subset=['line', 'nv_over', 'actual'])
    df = df[(df['nv_over'] > 0) & (df['nv_over'] < 1)].copy()
    df['gid'] = df['gid'].astype(str)
    df['pid'] = df['pid'].astype(str)
    mkts = ['player_points', 'player_rebounds', 'player_assists', 'player_threes']
    parts = []
    for k, m in enumerate(mkts, start=1):
        s = df[df['market'] == m][['gid', 'pid', 'season', 'line', 'nv_over', 'actual']].copy()
        s.columns = ['gid', 'pid', 'season', f'line{k}', f'p{k}', f'actual{k}']
        parts.append(s)
    t = parts[0]
    for s in parts[1:]:
        t = t.merge(s, on=['gid', 'pid', 'season'], how='inner')
    for k in range(1, 5):
        t[f'y{k}'] = (t[f'actual{k}'] > t[f'line{k}']).astype(int)
    t['idx'] = (8 * t['y1'] + 4 * t['y2'] + 2 * t['y3'] + t['y4']).astype(int)
    t['tie'] = 0
    for k in range(1, 5):
        t['tie'] += (t[f'actual{k}'] == t[f'line{k}']).astype(int)
    return t


def indep_cells(p):
    n = p.shape[0]
    out = np.empty((n, 16))
    u = 1.0 - p
    for s in range(16):
        bits = np.array([(s >> (3 - k)) & 1 for k in range(4)], dtype=bool)
        out[:, s] = np.prod(np.where(bits[None, :], p, u), axis=1)
    return out


def copula_cells_hp(p, R, abseps=1e-10, maxpts=200000):
    t = -ndtri(np.clip(p, 1e-9, 1 - 1e-9))
    out = np.empty((len(p), 16))
    for s in range(16):
        bits = np.array([(s >> (3 - k)) & 1 for k in range(4)], dtype=bool)
        sign = np.where(bits, -1.0, 1.0)
        h = np.where(bits[None, :], -t, t)
        Rs = R * np.outer(sign, sign)
        out[:, s] = stats.multivariate_normal.cdf(
            h, mean=np.zeros(4), cov=Rs, abseps=abseps, releps=0.0,
            maxpts=maxpts, rng=np.random.default_rng(20261247))
    return out


def main():
    r = json.load(open(HERE / 'result.json'))
    # ---- shard merge checks ----
    files = sorted(glob.glob(str(HERE / 'agent37_run' / '*' / 'output' / 'shard_*.json')))
    chk('shard_file_count_16', len(files) == 16, len(files))
    rows = []
    rho_set = set()
    shard_counts = []
    diag = dict(max_abs_sum_err=0.0, max_marg_err=0.0, clip_cells=0, raw_min=1.0, raw_max=0.0)
    for f in files:
        d = json.load(open(f))
        chk(f'seed_ok_{d["shard"]}', d['seed'] == 20261247, d['seed'])
        rows.extend(d['rows'])
        shard_counts.append(len(d['rows']))
        rho_set.add(json.dumps(d['rho_fits'], sort_keys=True))
        c = d['counts']
        diag['max_abs_sum_err'] = max(diag['max_abs_sum_err'], c['max_abs_sum_err'])
        diag['max_marg_err'] = max(diag['max_marg_err'], c['max_marg_err'])
        diag['clip_cells'] += c['clip_cells']
        diag['raw_min'] = min(diag['raw_min'], c['raw_min'])
        diag['raw_max'] = max(diag['raw_max'], c['raw_max'])
    df = pd.DataFrame(rows)
    chk('total_rows_10896', len(df) == 10896, len(df))
    chk('shard_rows_sum', sum(shard_counts) == len(df) and all(x > 0 for x in shard_counts))
    chk('unique_fold_gid_pid', not df.duplicated(['fold', 'gid', 'pid']).any())
    chk('games_871', df['gid'].nunique() == 871, df['gid'].nunique())
    chk('fold_rows', df.groupby('fold').size().to_dict() == {1: 5710, 2: 5186})
    chk('fold_games', df.groupby('fold')['gid'].nunique().to_dict() == {1: 437, 2: 434})
    chk('idx_range', bool(df['idx'].between(0, 15).all()))
    chk('rho_identical_across_shards', len(rho_set) == 1)
    chk('diag_matches_result', all(abs(diag[k] - r['diagnostics'][k]) < 1e-15
                                   if isinstance(diag[k], float) else diag[k] == r['diagnostics'][k]
                                   for k in diag))
    chk('zero_clipped_cells', diag['clip_cells'] == 0, diag['clip_cells'])
    chk('max_sum_err_lt_1e-4', diag['max_abs_sum_err'] < 1e-4, diag['max_abs_sum_err'])
    chk('max_marg_err_lt_1e-4', diag['max_marg_err'] < 1e-4, diag['max_marg_err'])
    chk('raw_probs_in_0_1', diag['raw_min'] > 0 and diag['raw_max'] < 1,
        (diag['raw_min'], diag['raw_max']))

    # ---- parquet quad checks ----
    q = quads_from_parquet()
    chk('quads_total_16370', len(q) == 16370, len(q))
    chk('quads_games_1294', q['gid'].nunique() == 1294, q['gid'].nunique())
    chk('quads_season_counts',
        q.groupby('season').size().to_dict() == {'2023-24': 5474, '2024-25': 5710, '2025-26': 5186})
    chk('zero_ties_test_rows', int(q[q['season'].isin(['2024-25', '2025-26'])]['tie'].sum()) == 0)
    te = q[q['season'].isin(['2024-25', '2025-26'])].copy()
    te['fold'] = np.where(te['season'] == '2024-25', 1, 2)
    key_q = set(map(tuple, te[['fold', 'gid', 'pid']].to_numpy()))
    key_r = set(map(tuple, df[['fold', 'gid', 'pid']].to_numpy()))
    chk('row_keys_match_parquet', key_q == key_r, (len(key_q), len(key_r)))
    m = df.merge(te[['fold', 'gid', 'pid', 'idx', 'p1', 'p2', 'p3', 'p4',
                     'y1', 'y2', 'y3', 'y4']], on=['fold', 'gid', 'pid'],
                 suffixes=('', '_q'))
    chk('merged_len', len(m) == 10896, len(m))
    chk('idx_matches_parquet', bool((m['idx'] == m['idx_q']).all()))
    for k in range(1, 5):
        chk(f'p{k}_matches_parquet', float(np.max(np.abs(m[f'p{k}'] - m[f'p{k}_q']))) < 1e-12)

    # ---- independence and event arithmetic ----
    p = df[['p1', 'p2', 'p3', 'p4']].to_numpy(float)
    ind = indep_cells(p)
    ar = np.arange(len(df))
    idx = df['idx'].to_numpy(int)
    onehot = np.eye(16)[idx]
    brier_ind_re = ((ind - onehot) ** 2).sum(axis=1)
    ll_ind_re = -np.log(np.clip(ind[ar, idx], 1e-6, 1 - 1e-6))
    chk('indep_rows_sum_1', float(np.max(np.abs(ind.sum(axis=1) - 1))) < 1e-12)
    chk('brier_ind_recomputed', float(np.max(np.abs(brier_ind_re - df['brier_ind']))) < 1e-10)
    chk('ll_ind_recomputed', float(np.max(np.abs(ll_ind_re - df['ll_ind']))) < 1e-10)
    chk('p1111_ind_is_prod', float(np.max(np.abs(df['p1111_ind'] - p.prod(axis=1)))) < 1e-12)
    ge3_cells = [7, 11, 13, 14, 15]
    pge3_ind_re = ind[:, ge3_cells].sum(axis=1)
    chk('pge3_ind_recomputed', float(np.max(np.abs(pge3_ind_re - df['pge3_ind']))) < 1e-12)
    chk('y1111_matches_idx', bool((df['y1111'].to_numpy() == (idx == 15).astype(float)).all()))
    chk('yge3_matches_idx', bool((df['yge3'].to_numpy() == np.isin(idx, ge3_cells).astype(float)).all()))
    chk('p1111_cop_bounds', bool(((df['p1111_cop'] >= 0) & (df['p1111_cop'] <= 1)).all()))
    chk('pge3_cop_ge_p1111', bool((df['pge3_cop'] >= df['p1111_cop'] - 1e-9).all()))
    chk('cop_brier_bounds', bool(((df['brier_cop'] >= 0) & (df['brier_cop'] <= 3)).all()))
    chk('cop_ll_positive', bool((df['ll_cop'] > 0).all()))

    # ---- rho / R checks ----
    rho = r['rho_fits']
    chk('rho_two_folds', len(rho) == 2 and [x['fold'] for x in rho] == [1, 2])
    for row in rho:
        R = np.eye(4)
        names = [('rho12', 0, 1), ('rho13', 0, 2), ('rho14', 0, 3),
                 ('rho23', 1, 2), ('rho24', 1, 3), ('rho34', 2, 3)]
        for nm, i, j in names:
            R[i, j] = R[j, i] = row[nm]
        ev = np.linalg.eigvalsh(R)
        chk(f'R_sym_f{row["fold"]}', float(np.max(np.abs(R - R.T))) < 1e-15)
        chk(f'R_diag_f{row["fold"]}', bool(np.all(np.diag(R) == 1.0)))
        chk(f'R_pd_f{row["fold"]}', float(ev.min()) > 0 and abs(float(ev.min()) - row['min_eig']) < 1e-12,
            (float(ev.min()), row['min_eig']))
        chk(f'R_not_projected_f{row["fold"]}', row['projected'] is False)
        chk(f'rho_bounds_f{row["fold"]}', all(abs(row[nm]) <= 0.95 for nm, _, _ in names))
        chk(f'rho14_mechanical_f{row["fold"]}', 0.60 <= row['rho14'] <= 0.85, row['rho14'])
    for nm, _, _ in [('rho12', 0, 1), ('rho13', 0, 2), ('rho14', 0, 3),
                     ('rho23', 1, 2), ('rho24', 1, 3), ('rho34', 2, 3)]:
        chk(f'rho_stable_{nm}', abs(rho[0][nm] - rho[1][nm]) < 0.10,
            (rho[0][nm], rho[1][nm]))
    ref = r.get('round546_pra_rho_reference') or []
    if len(ref) == 2:
        for nm, key in [('rho12', 'rho12'), ('rho13', 'rho13'), ('rho23', 'rho23')]:
            chk(f'rho_{nm}_vs_546_f1', abs(rho[0][nm] - ref[0][key]) < 0.05,
                (rho[0][nm], ref[0][key]))
    else:
        chk('rho_546_reference_present', False)

    # ---- high precision spot recomputation on 8 deterministic rows ----
    keys = []
    for fold in (1, 2):
        sub = df[df['fold'] == fold].sort_values(['gid', 'pid']).reset_index(drop=True)
        for pos in (0, 137, 500, 1000):
            keys.append(sub.iloc[pos][['fold', 'gid', 'pid']].to_dict())
    spot_rows = pd.DataFrame(keys)
    sp = spot_rows.merge(df, on=['fold', 'gid', 'pid'])
    chk('spot_rows_8', len(sp) == 8, len(sp))
    max_brier_diff = 0.0
    max_ll_diff = 0.0
    max_p1111_diff = 0.0
    max_pge3_diff = 0.0
    max_sum_err_hp = 0.0
    max_marg_err_hp = 0.0
    for fold in (1, 2):
        s = sp[sp['fold'] == fold]
        row = [x for x in rho if x['fold'] == fold][0]
        R = np.eye(4)
        for nm, i, j in [('rho12', 0, 1), ('rho13', 0, 2), ('rho14', 0, 3),
                         ('rho23', 1, 2), ('rho24', 1, 3), ('rho34', 2, 3)]:
            R[i, j] = R[j, i] = row[nm]
        pv = s[['p1', 'p2', 'p3', 'p4']].to_numpy(float)
        cells = copula_cells_hp(pv, R)
        max_sum_err_hp = max(max_sum_err_hp, float(np.max(np.abs(cells.sum(axis=1) - 1))))
        m1 = cells[:, [8, 9, 10, 11, 12, 13, 14, 15]].sum(axis=1)
        m2 = cells[:, [4, 5, 6, 7, 12, 13, 14, 15]].sum(axis=1)
        m3 = cells[:, [2, 3, 6, 7, 10, 11, 14, 15]].sum(axis=1)
        m4 = cells[:, [1, 3, 5, 7, 9, 11, 13, 15]].sum(axis=1)
        max_marg_err_hp = max(max_marg_err_hp,
                              float(max(np.max(np.abs(m1 - pv[:, 0])), np.max(np.abs(m2 - pv[:, 1])),
                                        np.max(np.abs(m3 - pv[:, 2])), np.max(np.abs(m4 - pv[:, 3])))))
        cells_c = np.clip(cells, 0, 1)
        cells_c = cells_c / cells_c.sum(axis=1, keepdims=True)
        sidx = s['idx'].to_numpy(int)
        oh = np.eye(16)[sidx]
        bc = ((cells_c - oh) ** 2).sum(axis=1)
        lc = -np.log(np.clip(cells_c[np.arange(len(sidx)), sidx], 1e-6, 1 - 1e-6))
        max_brier_diff = max(max_brier_diff, float(np.max(np.abs(bc - s['brier_cop'].to_numpy()))))
        max_ll_diff = max(max_ll_diff, float(np.max(np.abs(lc - s['ll_cop'].to_numpy()))))
        max_p1111_diff = max(max_p1111_diff, float(np.max(np.abs(cells_c[:, 15] - s['p1111_cop'].to_numpy()))))
        max_pge3_diff = max(max_pge3_diff, float(np.max(np.abs(cells_c[:, ge3_cells].sum(axis=1) - s['pge3_cop'].to_numpy()))))
    # scipy Genz randomized-QMC called independently per orthant cell carries
    # ~1e-6 absolute noise even at abseps=1e-10 / maxpts=200000 (5.6e-7 observed)
    chk('hp_sum_err_lt_5e-6', max_sum_err_hp < 5e-6, max_sum_err_hp)
    chk('hp_marg_err_lt_5e-6', max_marg_err_hp < 5e-6, max_marg_err_hp)
    chk('spot_brier_diff_lt_2e-3', max_brier_diff < 2e-3, max_brier_diff)
    chk('spot_ll_diff_lt_5e-3', max_ll_diff < 5e-3, max_ll_diff)
    chk('spot_p1111_diff_lt_1e-4', max_p1111_diff < 1e-4, max_p1111_diff)
    chk('spot_pge3_diff_lt_1e-4', max_pge3_diff < 1e-4, max_pge3_diff)

    # ---- look arithmetic / Holm ----
    df['d_brier'] = df['brier_cop'] - df['brier_ind']
    df['d_ll'] = df['ll_cop'] - df['ll_ind']
    df['d_event4'] = (df['p1111_cop'] - df['y1111']) ** 2 - (df['p1111_ind'] - df['y1111']) ** 2
    looks = r['looks']
    names = sorted(looks.keys())
    chk('three_looks', len(names) == 3)
    chk('look_names_exact', names == sorted([
        'nba_quad4_joint_brier_quad_copula_minus_indep',
        'nba_quad4_joint_logloss_quad_copula_minus_indep',
        'nba_quad4_all4over_event_brier_quad_copula_minus_indep']))
    b = looks['nba_quad4_joint_brier_quad_copula_minus_indep']
    l = looks['nba_quad4_joint_logloss_quad_copula_minus_indep']
    e = looks['nba_quad4_all4over_event_brier_quad_copula_minus_indep']
    chk('brier_effect_matches_mean', abs(b['effect'] - float(df['d_brier'].mean())) < 1e-12,
        (b['effect'], float(df['d_brier'].mean())))
    chk('logloss_effect_matches_mean', abs(l['effect'] - float(df['d_ll'].mean())) < 1e-12)
    chk('event_effect_matches_mean', abs(e['effect'] - float(df['d_event4'].mean())) < 1e-12)
    chk('brier_copula_mean_matches', abs(b['brier_copula'] - float(df['brier_cop'].mean())) < 1e-12)
    chk('brier_indep_mean_matches', abs(b['brier_indep'] - float(df['brier_ind'].mean())) < 1e-12)
    chk('ll_copula_mean_matches', abs(l['ll_copula'] - float(df['ll_cop'].mean())) < 1e-12)
    chk('ll_indep_mean_matches', abs(l['ll_indep'] - float(df['ll_ind'].mean())) < 1e-12)
    chk('event_brier_copula_matches',
        abs(e['event_brier_copula'] - float(((df['p1111_cop'] - df['y1111']) ** 2).mean())) < 1e-12)
    chk('event_brier_indep_matches',
        abs(e['event_brier_indep'] - float(((df['p1111_ind'] - df['y1111']) ** 2).mean())) < 1e-12)
    chk('hit_all4_matches', abs(e['hit_all4'] - float(df['y1111'].mean())) < 1e-12)
    chk('mean_p1111_cop_matches', abs(e['mean_p1111_copula'] - float(df['p1111_cop'].mean())) < 1e-12)
    chk('mean_p1111_ind_matches', abs(e['mean_p1111_indep'] - float(df['p1111_ind'].mean())) < 1e-12)
    chk('looks_n_10896', all(x['n'] == 10896 for x in looks.values()))
    chk('looks_games_871', all(x['n_games'] == 871 for x in looks.values()))
    for nm, x in looks.items():
        chk(f'ci_contains_effect_{nm}', x['ci'][0] < x['effect'] < x['ci'][1], x['ci'])
        chk(f'ci_strictly_below_0_{nm}', x['ci'][1] < 0, x['ci'])
    adj = holm([x['p_norm'] for x in looks.values()])
    for (nm, x), qv in zip(looks.items(), adj):
        chk(f'holm_recomputed_{nm}', math.isclose(x['holm_p'], float(qv), rel_tol=1e-12, abs_tol=0.0),
            (x['holm_p'], float(qv)))
        chk(f'holm_le_005_{nm}', x['holm_p'] <= 0.05, x['holm_p'])
    pf = r['per_fold']
    for f in (1, 2):
        pff = pf[f'fold{f}']
        chk(f'fold{f}_brier_negative', pff['delta_brier'] < 0, pff['delta_brier'])
        chk(f'fold{f}_ll_negative', pff['delta_logloss'] < 0, pff['delta_logloss'])
        chk(f'fold{f}_event4_negative', pff['delta_event4'] < 0, pff['delta_event4'])
        sub = df[df['fold'] == f]
        chk(f'fold{f}_brier_matches', abs(pff['delta_brier'] - float(sub['d_brier'].mean())) < 1e-12)
        chk(f'fold{f}_ll_matches', abs(pff['delta_logloss'] - float(sub['d_ll'].mean())) < 1e-12)
        gm = sub.groupby('gid')['d_brier'].mean()
        chk(f'fold{f}_game_equal_matches',
            abs(pff['game_equal_delta_brier'] - float(gm.mean())) < 1e-12)
    wmean = (pf['fold1']['n'] * pf['fold1']['delta_brier'] + pf['fold2']['n'] * pf['fold2']['delta_brier']) / 10896
    chk('pooled_equals_weighted_folds', abs(wmean - b['effect']) < 1e-12, (wmean, b['effect']))
    gm_all = df.groupby('gid')['d_brier'].mean()
    chk('game_equal_pooled_matches',
        abs(r['game_equal_sensitivity']['effect'] - float(gm_all.mean())) < 1e-12)
    # marginal calibration
    for k in range(1, 5):
        mc = r['marginal_calibration'][f'p{k}']
        chk(f'marginal_realized_p{k}', abs(mc['realized'] - float(te[f'y{k}'].mean())) < 1e-12)
        chk(f'marginal_mean_p{k}', abs(mc['mean_p'] - float(df[f'p{k}'].mean())) < 1e-12)
        chk(f'marginal_overpricing_p{k}', mc['mean_p'] > mc['realized'])
    # event descriptives
    ev = r['event_descriptives']
    chk('ge3_hit_matches', abs(ev['ge3_hit'] - float(df['yge3'].mean())) < 1e-12)
    chk('delta_ge3_matches', abs(ev['delta_ge3_brier'] - float(
        ((df['pge3_cop'] - df['yge3']) ** 2 - (df['pge3_ind'] - df['yge3']) ** 2).mean())) < 1e-12)
    # training-empirical baseline check
    teb = r['training_empirical_baseline']
    tr = q[q['season'] == '2023-24']
    freq = np.bincount(tr['idx'].to_numpy(), minlength=16) / len(tr)
    chk('const_freq_fold1_matches', float(np.max(np.abs(freq - np.array(teb['per_fold']['fold1']['freq'])))) < 1e-12)
    chk('const_freq_sums_1',
        all(abs(sum(teb['per_fold'][k]['freq']) - 1.0) < 1e-12 for k in teb['per_fold']))
    # ledger checks
    chk('ledger_look_count_3', look_ledger.look_count(r['sample_id']) == 3,
        look_ledger.look_count(r['sample_id']))
    chk('ledger_is_closed', look_ledger.is_closed(r['sample_id']))
    led = [x for x in look_ledger._read() if x['sample_id'] == r['sample_id']]
    chk('ledger_3_rows_round_547', len(led) == 3 and all(str(x['round']) == '547' for x in led))
    variants = {x['variant']: x for x in led}
    chk('ledger_variants_match', set(variants.keys()) == set(looks.keys()))
    for nm, x in looks.items():
        lx = variants.get(nm)
        chk(f'ledger_effect_{nm}', lx is not None and abs(lx['effect'] - x['effect']) < 1e-12)
        chk(f'ledger_n_{nm}', lx is not None and lx['n'] == x['n'])
    chk('no_promotion', r['promotion'] is False)
    chk('prereg_exists', (HERE / 'PREREG.md').exists() and (HERE / 'PREREG.md').stat().st_size > 1000)

    npass = sum(c['pass'] for c in CHECKS)
    out = {'checks': CHECKS, 'n_pass': npass, 'n_total': len(CHECKS)}
    with open(HERE / 'verification.json', 'w') as f:
        json.dump(out, f, indent=2)
    print(f'VERIFICATION: {npass}/{len(CHECKS)} PASS')
    if npass != len(CHECKS):
        sys.exit(1)


if __name__ == '__main__':
    main()
