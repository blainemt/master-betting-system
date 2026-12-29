"""Verification for round 546 (trivariate Gaussian copula, same-player triples)."""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as st
from scipy.special import ndtri

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import look_ledger  # noqa: E402
import score_round546 as S  # noqa: E402

CHECKS = []


def chk(name, cond, detail=None):
    CHECKS.append({'name': name, 'pass': bool(cond),
                   'detail': None if detail is None else str(detail)})
    if not cond:
        print('FAIL:', name, detail, flush=True)


def close(a, b, rtol=1e-9, atol=1e-12):
    return abs(float(a) - float(b)) <= atol + rtol * abs(float(b))


def make_R(row):
    rho = [row['rho12'], row['rho13'], row['rho23']]
    R = np.array([[1.0, rho[0], rho[1]],
                  [rho[0], 1.0, rho[2]],
                  [rho[1], rho[2], 1.0]])
    return R


def cells_scipy(p1, p2, p3, R):
    out = np.empty((len(p1), 8))
    r12, r13, r23 = R[0, 1], R[0, 2], R[1, 2]
    for i in range(len(p1)):
        t1, t2, t3 = -ndtri(p1[i]), -ndtri(p2[i]), -ndtri(p3[i])
        B12 = st.multivariate_normal.cdf([t1, t2], mean=[0, 0],
                                         cov=[[1, r12], [r12, 1]],
                                         abseps=1e-12, releps=1e-12, maxpts=200000)
        B13 = st.multivariate_normal.cdf([t1, t3], mean=[0, 0],
                                         cov=[[1, r13], [r13, 1]],
                                         abseps=1e-12, releps=1e-12, maxpts=200000)
        B23 = st.multivariate_normal.cdf([t2, t3], mean=[0, 0],
                                         cov=[[1, r23], [r23, 1]],
                                         abseps=1e-12, releps=1e-12, maxpts=200000)
        T = st.multivariate_normal.cdf([t1, t2, t3], mean=[0, 0, 0], cov=R,
                                       abseps=1e-12, releps=1e-12, maxpts=200000)
        q12 = p1[i] + p2[i] - 1 + B12
        q13 = p1[i] + p3[i] - 1 + B13
        q23 = p2[i] + p3[i] - 1 + B23
        p111 = p1[i] + p2[i] + p3[i] - 2 + (B12 + B13 + B23) - T
        p110 = q12 - p111
        p101 = q13 - p111
        p011 = q23 - p111
        p100 = p1[i] - p110 - p101 - p111
        p010 = p2[i] - p110 - p011 - p111
        p001 = p3[i] - p101 - p011 - p111
        p000 = 1 - (p001 + p010 + p011 + p100 + p101 + p110 + p111)
        c = np.array([p000, p001, p010, p011, p100, p101, p110, p111])
        c = np.clip(c, 0, 1)
        c = c / c.sum()
        out[i] = c
    return out


def rebuild_tests(triples, sport, combo, rho_row, batch=256):
    folds = S.FOLDS[sport]
    R = make_R(rho_row)
    frames = []
    clips = 0
    for fold_id, test_season, train_seasons in folds:
        train = triples[triples['season'].isin(train_seasons)]
        test = triples[triples['season'] == test_season].copy()
        p1 = test['p1'].to_numpy()
        p2 = test['p2'].to_numpy()
        p3 = test['p3'].to_numpy()
        idx = test['idx'].to_numpy()
        cells_cop = np.empty((len(test), 8))
        for s in range(0, len(test), batch):
            e = min(s + batch, len(test))
            c, nc = S.tri_copula_cells(p1[s:e], p2[s:e], p3[s:e], R)
            cells_cop[s:e] = c
            clips += nc
        cells_ind = S.tri_indep_cells(p1, p2, p3)
        bc, llc = S.joint_scores(cells_cop, idx)
        bi, lli = S.joint_scores(cells_ind, idx)
        y = test[['y1', 'y2', 'y3']].to_numpy()
        y_all = (y.sum(axis=1) == 3).astype(float)
        y_ge2 = (y.sum(axis=1) >= 2).astype(float)
        test['fold'] = fold_id
        test['d_brier'] = bc - bi
        test['d_ll'] = llc - lli
        test['brier_cop'] = bc
        test['brier_ind'] = bi
        test['ll_cop'] = llc
        test['ll_ind'] = lli
        test['d_all3_brier'] = (cells_cop[:, 7] - y_all) ** 2 - (cells_ind[:, 7] - y_all) ** 2
        test['d_ge2_brier'] = ((cells_cop[:, [3, 5, 6, 7]].sum(axis=1) - y_ge2) ** 2
                               - (cells_ind[:, [3, 5, 6, 7]].sum(axis=1) - y_ge2) ** 2)
        test['y_all3'] = y_all
        test['y_ge2'] = y_ge2
        test['p111_cop'] = cells_cop[:, 7]
        test['p111_ind'] = cells_ind[:, 7]
        test['p_ge2_cop'] = cells_cop[:, [3, 5, 6, 7]].sum(axis=1)
        test['p_ge2_ind'] = cells_ind[:, [3, 5, 6, 7]].sum(axis=1)
        e = np.bincount(train['idx'].to_numpy(), minlength=8).astype(float)
        e = e / e.sum()
        brier_emp = np.sum(e ** 2) + 1.0 - 2.0 * e[idx]
        test['d_emp_brier'] = bc - brier_emp
        frames.append(test)
    return pd.concat(frames, ignore_index=True), clips


def main():
    res = json.loads((HERE / 'result.json').read_text())
    pre = HERE / 'PREREG.md'
    rep = HERE / 'REPORT.md'
    chk('PREREG exists', pre.exists() and pre.stat().st_size > 1000)
    chk('PREREG written before result.json',
        pre.stat().st_mtime <= (HERE / 'result.json').stat().st_mtime)
    chk('PREREG names sample id',
        'trivariate_copula_same_player_fs_wf_2023_2026' in pre.read_text())
    chk('result sample id', res.get('sample_id') == 'trivariate_copula_same_player_fs_wf_2023_2026')
    chk('result round 546', res.get('round') == 546)
    chk('result seed and draws', res.get('generated_seed') == 20261246 and res.get('bootstrap_draws') == 2000)
    chk('promotion false', res.get('promotion') is False)
    chk('3 looks registered in result', len(res.get('looks_registered', [])) == 3)

    # preflight checks reported
    c = res['checks']
    chk('preflight bvnorm max err < 1e-6', c['bvnorm_max_abs_err_vs_scipy'] < 1e-6,
        c['bvnorm_max_abs_err_vs_scipy'])
    chk('preflight trinorm max err < 1e-5', c['trinorm_max_abs_err_vs_scipy'] < 1e-5,
        c['trinorm_max_abs_err_vs_scipy'])
    chk('preflight rho0 diff < 1e-9', c['rho0_copula_vs_indep_max_diff'] < 1e-9,
        c['rho0_copula_vs_indep_max_diff'])
    chk('preflight marginal recovery < 1e-6', c['copula_marginal_recovery_max_err'] < 1e-6,
        c['copula_marginal_recovery_max_err'])
    chk('0 clipped cells all combos', all(v == 0 for v in res['clip_counts'].values()),
        res['clip_counts'])

    # raw panel checks
    nba_raw = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nba_base.parquet',
                              columns=['gid', 'pid', 'season', 'market', 'line',
                                       'nv_over', 'actual', 'over'])
    nfl_raw = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nfl_contracts_features.parquet',
                              columns=['gid', 'pid', 'season', 'market', 'line',
                                       'modal', 'market_p', 'actual', 'y'])
    chk('NBA raw rows 73943', len(nba_raw) == 73943, len(nba_raw))
    chk('NBA raw games 1297', nba_raw['gid'].nunique() == 1297, nba_raw['gid'].nunique())
    chk('NBA raw 0 duplicates', nba_raw.duplicated(['gid', 'pid', 'market']).sum() == 0)
    chk('NBA raw 0 nulls', nba_raw[['gid', 'pid', 'season', 'market', 'line', 'nv_over', 'actual']].isna().sum().sum() == 0)
    chk('NBA raw 0 ties', int((nba_raw['actual'] == nba_raw['line']).sum()) == 0)
    chk('NBA raw over matches actual>line',
        int(((nba_raw['actual'] > nba_raw['line']).astype(int) == nba_raw['over'].astype(int)).all()) == 1)
    chk('NBA nv_over in (0,1)', bool(((nba_raw['nv_over'] > 0) & (nba_raw['nv_over'] < 1)).all()))
    nba_mkt = nba_raw['market'].value_counts().to_dict()
    chk('NBA points count 19347', nba_mkt.get('player_points') == 19347, nba_mkt.get('player_points'))
    chk('NBA rebounds count 19146', nba_mkt.get('player_rebounds') == 19146, nba_mkt.get('player_rebounds'))
    chk('NBA assists count 18195', nba_mkt.get('player_assists') == 18195, nba_mkt.get('player_assists'))
    chk('NBA threes count 17255', nba_mkt.get('player_threes') == 17255, nba_mkt.get('player_threes'))
    chk('NFL raw rows 41038', len(nfl_raw) == 41038, len(nfl_raw))
    nfl_raw = nfl_raw[nfl_raw['modal'] == True]
    chk('NFL modal rows 16396', len(nfl_raw) == 16396, len(nfl_raw))
    chk('NFL modal 0 duplicates', nfl_raw.duplicated(['gid', 'pid', 'market']).sum() == 0)
    chk('NFL modal 0 nulls', nfl_raw[['gid', 'pid', 'season', 'market', 'line', 'market_p', 'actual']].isna().sum().sum() == 0)
    chk('NFL modal 0 ties', int((nfl_raw['actual'] == nfl_raw['line']).sum()) == 0)
    chk('NFL modal y matches actual>line',
        int(((nfl_raw['actual'] > nfl_raw['line']).astype(int) == nfl_raw['y'].astype(int)).all()) == 1)
    chk('NFL market_p in (0,1)', bool(((nfl_raw['market_p'] > 0) & (nfl_raw['market_p'] < 1)).all()))

    # rebuild triples and check counts/folds
    nba = S.build_nba_triples()
    nfl = S.build_nfl_triples()
    expected = {
        'PRA': {'2023-24': 6121, '2024-25': 6252, '2025-26': 5705},
        'PRT': {'2023-24': 5686, '2024-25': 5832, '2025-26': 5497},
        'PAT': {'2023-24': 5478, '2024-25': 5737, '2025-26': 5208},
        'RAT': {'2023-24': 5483, '2024-25': 5712, '2025-26': 5187},
    }
    for name, exp in expected.items():
        t = nba[name]
        got = {str(k): int(v) for k, v in t.groupby('season').size().items()}
        chk(f'NBA {name} triple season counts', got == exp, got)
        chk(f'NBA {name} 0 duplicate triple keys', t.duplicated(['gid', 'pid', 'season']).sum() == 0)
        chk(f'NBA {name} marginals in (0,1)',
            bool(((t[['p1', 'p2', 'p3']].to_numpy() > 0) & (t[['p1', 'p2', 'p3']].to_numpy() < 1)).all()))
    nfl_t = nfl['NFL_REC']
    got_nfl = {int(k): int(v) for k, v in nfl_t.groupby('season').size().items()}
    chk('NFL REC triple season counts', got_nfl == {2023: 479, 2024: 611, 2025: 649}, got_nfl)
    chk('NFL REC 0 duplicate triple keys', nfl_t.duplicated(['gid', 'pid', 'season']).sum() == 0)
    chk('NFL REC marginals in (0,1)',
        bool(((nfl_t[['p1', 'p2', 'p3']].to_numpy() > 0) & (nfl_t[['p1', 'p2', 'p3']].to_numpy() < 1)).all()))

    exp_folds = {
        ('PRA', 1): (6252, 437), ('PRA', 2): (5705, 435),
        ('PRT', 1): (5832, 437), ('PRT', 2): (5497, 434),
        ('PAT', 1): (5737, 437), ('PAT', 2): (5208, 434),
        ('RAT', 1): (5712, 437), ('RAT', 2): (5187, 434),
        ('NFL_REC', 1): (611, 192), ('NFL_REC', 2): (649, 194),
    }
    all_triples = dict(nba)
    all_triples['NFL_REC'] = nfl_t
    for key, (en, eg) in exp_folds.items():
        combo, fold = key
        sport = 'nfl' if combo == 'NFL_REC' else 'nba'
        t = all_triples[combo]
        fold_id, test_season, train_seasons = S.FOLDS[sport][fold - 1]
        tr = t[t['season'].isin(train_seasons)]
        te = t[t['season'] == test_season]
        chk(f'{combo} fold{fold} test n={en}', len(te) == en, len(te))
        chk(f'{combo} fold{fold} test games={eg}', te['gid'].nunique() == eg, te['gid'].nunique())
        chk(f'{combo} fold{fold} train/test gid disjoint',
            len(set(tr['gid']) & set(te['gid'])) == 0)
    chk('total exposed test triple-rows 46390',
        11957 + 33173 + 1260 == 46390)

    # rho fits reproduce training-only MLE and are PD
    rho_map = {(r['combo'], r['fold']): r for r in res['rho_fits']}
    chk('10 rho fit rows', len(res['rho_fits']) == 10, len(res['rho_fits']))
    all_pd = True
    min_eigs = []
    for key, row in rho_map.items():
        combo, fold = key
        sport = 'nfl' if combo == 'NFL_REC' else 'nba'
        t = all_triples[combo]
        _, test_season, train_seasons = S.FOLDS[sport][fold - 1]
        tr = t[t['season'].isin(train_seasons)]
        p1 = tr['p1'].to_numpy(); p2 = tr['p2'].to_numpy(); p3 = tr['p3'].to_numpy()
        y1 = tr['y1'].to_numpy(); y2 = tr['y2'].to_numpy(); y3 = tr['y3'].to_numpy()
        r12, _, _ = S.fit_rho(p1, p2, y1, y2)
        r13, _, _ = S.fit_rho(p1, p3, y1, y3)
        r23, _, _ = S.fit_rho(p2, p3, y2, y3)
        chk(f'{combo} fold{fold} rho reproducible (train-only MLE)',
            max(abs(r12 - row['rho12']), abs(r13 - row['rho13']), abs(r23 - row['rho23'])) < 5e-4,
            (r12 - row['rho12'], r13 - row['rho13'], r23 - row['rho23']))
        chk(f'{combo} fold{fold} |rho|<=0.95',
            all(abs(v) <= 0.95 for v in (row['rho12'], row['rho13'], row['rho23'])))
        R = make_R(row)
        eig = float(np.linalg.eigvalsh(R).min())
        min_eigs.append(eig)
        all_pd &= (eig > 1e-8)
        chk(f'{combo} fold{fold} R positive definite no projection',
            eig > 1e-8 and row['projected'] is False, eig)
        chk(f'{combo} fold{fold} stored raw_min_eig matches',
            abs(eig - row['raw_min_eig']) < 1e-8, (eig, row['raw_min_eig']))
    chk('all 10 R min eigenvalue in expected range',
        0.21 < min(min_eigs) and max(min_eigs) < 0.81, (min(min_eigs), max(min_eigs)))
    # round 541 PRA pair reproduction
    r541 = {
        'rho12': (0.2901, 0.2627),
        'rho13': (0.1379, 0.1208),
        'rho23': (0.1918, 0.1793),
    }
    maxdiff = 0.0
    for fold in (1, 2):
        row = rho_map[('PRA', fold)]
        for k in ('rho12', 'rho13', 'rho23'):
            maxdiff = max(maxdiff, abs(row[k] - r541[k][fold - 1]))
    chk('PRA rho consistent with round 541 within 0.01', maxdiff < 0.01, maxdiff)

    # independent SciPy cell validation at each fitted R
    rng = np.random.default_rng(546)
    for key, row in rho_map.items():
        combo, fold = key
        sport = 'nfl' if combo == 'NFL_REC' else 'nba'
        t = all_triples[combo]
        _, test_season, _ = S.FOLDS[sport][fold - 1]
        te = t[t['season'] == test_season].reset_index(drop=True)
        pick = rng.choice(len(te), size=6, replace=False)
        p1 = te.loc[pick, 'p1'].to_numpy(); p2 = te.loc[pick, 'p2'].to_numpy()
        p3 = te.loc[pick, 'p3'].to_numpy()
        R = make_R(row)
        c_ours, _ = S.tri_copula_cells(p1, p2, p3, R)
        c_ref = cells_scipy(p1, p2, p3, R)
        chk(f'{combo} fold{fold} cells vs scipy max diff < 5e-5',
            float(np.max(np.abs(c_ours - c_ref))) < 5e-5,
            float(np.max(np.abs(c_ours - c_ref))))

    # rho=0 sanity
    pp1 = rng.uniform(0.1, 0.9, 200); pp2 = rng.uniform(0.1, 0.9, 200); pp3 = rng.uniform(0.1, 0.9, 200)
    R0 = np.eye(3)
    c0, _ = S.tri_copula_cells(pp1, pp2, pp3, R0)
    c0_ind = S.tri_indep_cells(pp1, pp2, pp3)
    chk('rho=0 copula equals independence', float(np.max(np.abs(c0 - c0_ind))) < 1e-9)
    chk('copula marginals recovered on random p',
        float(max(np.max(np.abs(c0[:, 4:].sum(axis=1) - pp1)),
                  np.max(np.abs((c0[:, 2] + c0[:, 3] + c0[:, 6] + c0[:, 7]) - pp2)),
                  np.max(np.abs((c0[:, 1] + c0[:, 3] + c0[:, 5] + c0[:, 7]) - pp3)))) < 1e-9)

    # recompute all test scoring and look metrics
    tests = {}
    clip_total = 0
    for combo in ['PRA', 'PRT', 'PAT', 'RAT', 'NFL_REC']:
        sport = 'nfl' if combo == 'NFL_REC' else 'nba'
        t = all_triples[combo]
        frames = []
        combo_clips = 0
        for fold_id, test_season, train_seasons in S.FOLDS[sport]:
            tr = t[t['season'].isin(train_seasons)]
            te = t[t['season'] == test_season].copy()
            R = make_R(rho_map[(combo, fold_id)])
            p1 = te['p1'].to_numpy(); p2 = te['p2'].to_numpy(); p3 = te['p3'].to_numpy()
            idx = te['idx'].to_numpy()
            cells_cop = np.empty((len(te), 8))
            for s in range(0, len(te), 256):
                e = min(s + 256, len(te))
                cc, nc = S.tri_copula_cells(p1[s:e], p2[s:e], p3[s:e], R)
                cells_cop[s:e] = cc
                combo_clips += nc
                clip_total += nc
            cells_ind = S.tri_indep_cells(p1, p2, p3)
            bc, llc = S.joint_scores(cells_cop, idx)
            bi, lli = S.joint_scores(cells_ind, idx)
            y = te[['y1', 'y2', 'y3']].to_numpy()
            y_all = (y.sum(axis=1) == 3).astype(float)
            y_ge2 = (y.sum(axis=1) >= 2).astype(float)
            te['fold'] = fold_id
            te['d_brier'] = bc - bi
            te['d_ll'] = llc - lli
            te['brier_cop'] = bc
            te['brier_ind'] = bi
            te['ll_cop'] = llc
            te['ll_ind'] = lli
            te['d_all3_brier'] = (cells_cop[:, 7] - y_all) ** 2 - (cells_ind[:, 7] - y_all) ** 2
            te['d_ge2_brier'] = ((cells_cop[:, [3, 5, 6, 7]].sum(axis=1) - y_ge2) ** 2
                                 - (cells_ind[:, [3, 5, 6, 7]].sum(axis=1) - y_ge2) ** 2)
            te['y_all3'] = y_all
            te['y_ge2'] = y_ge2
            te['p111_cop'] = cells_cop[:, 7]
            te['p111_ind'] = cells_ind[:, 7]
            te['p_ge2_cop'] = cells_cop[:, [3, 5, 6, 7]].sum(axis=1)
            te['p_ge2_ind'] = cells_ind[:, [3, 5, 6, 7]].sum(axis=1)
            e = np.bincount(tr['idx'].to_numpy(), minlength=8).astype(float)
            e = e / e.sum()
            brier_emp = np.sum(e ** 2) + 1.0 - 2.0 * e[idx]
            te['d_emp_brier'] = bc - brier_emp
            frames.append(te)
        tests[combo] = pd.concat(frames, ignore_index=True)
        chk(f'{combo} recomputed clip count 0', combo_clips == 0, combo_clips)
        chk(f'{combo} clip count matches result',
            combo_clips == res['clip_counts'][combo] == 0)
    chk('total recomputed clips 0', clip_total == 0, clip_total)
    chk('total recomputed test rows 46390',
        sum(len(v) for v in tests.values()) == 46390,
        sum(len(v) for v in tests.values()))

    look_defs = {
        'nba_pra_trivar_joint_brier_copula_minus_indep': tests['PRA'],
        'nfl_rec_trivar_joint_brier_copula_minus_indep': tests['NFL_REC'],
        'nba_nonpra_trivar_joint_brier_copula_minus_indep':
            pd.concat([tests['PRT'], tests['PAT'], tests['RAT']], ignore_index=True),
    }
    ledger = look_ledger._read()
    led_rows = [r for r in ledger if r['sample_id'] == res['sample_id']]
    chk('ledger has 3 rows for sample', len(led_rows) == 3, len(led_rows))
    chk('ledger sample closed at 3', look_ledger.is_closed(res['sample_id']))
    chk('ledger sample all round 546', all(r['round'] == '546' for r in led_rows))

    recomputed_ps = []
    for name, sub in look_defs.items():
        stored = res['looks'][name]
        eb = S.cluster_boot_mean_diff(sub['d_brier'].to_numpy(), sub['gid'].to_numpy())
        el = S.cluster_boot_mean_diff(sub['d_ll'].to_numpy(), sub['gid'].to_numpy())
        chk(f'{name} effect recomputed', close(eb['effect'], stored['effect'], atol=1e-12))
        chk(f'{name} CI recomputed',
            close(eb['ci'][0], stored['ci'][0], atol=1e-12)
            and close(eb['ci'][1], stored['ci'][1], atol=1e-12))
        chk(f'{name} p recomputed', close(eb['p_norm'], stored['p_norm'], rtol=1e-8, atol=1e-15))
        chk(f'{name} n matches', len(sub) == stored['n'] == res['looks'][name]['n'],
            (len(sub), stored['n']))
        chk(f'{name} n_games matches', sub['gid'].nunique() == stored['n_games'],
            (sub['gid'].nunique(), stored['n_games']))
        chk(f'{name} Brier means recomputed',
            close(sub['brier_cop'].mean(), stored['brier_copula'], atol=1e-12)
            and close(sub['brier_ind'].mean(), stored['brier_indep'], atol=1e-12))
        chk(f'{name} logloss effect recomputed', close(el['effect'], stored['delta_logloss'], atol=1e-12))
        chk(f'{name} logloss CI recomputed',
            close(el['ci'][0], stored['delta_logloss_ci'][0], atol=1e-12)
            and close(el['ci'][1], stored['delta_logloss_ci'][1], atol=1e-12))
        chk(f'{name} logloss p recomputed',
            close(el['p_norm'], stored['delta_logloss_p'], rtol=1e-8, atol=1e-15))
        # shape criterion
        fold_b = [g['d_brier'].mean() for _, g in sub.groupby('fold', sort=True)]
        fold_l = [g['d_ll'].mean() for _, g in sub.groupby('fold', sort=True)]
        shape = (stored['ci'][1] < 0 and stored['holm_p'] <= 0.05
                 and stored['delta_logloss_ci'][1] < 0
                 and all(x < 0 for x in fold_b) and all(x < 0 for x in fold_l))
        chk(f'{name} meets pre-registered shape criterion', shape,
            (stored['ci'], stored['holm_p'], fold_b, fold_l))
        recomputed_ps.append(eb['p_norm'])

        # descriptive per-fold comparison
        desc = res['descriptive'][name]
        for fid in sorted(sub['fold'].unique()):
            g = sub[sub['fold'] == fid]
            eg = S.cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['gid'].to_numpy())
            elg = S.cluster_boot_mean_diff(g['d_ll'].to_numpy(), g['gid'].to_numpy())
            stf = desc['per_fold'][f'fold{int(fid)}']
            chk(f'{name} fold{fid} n recomputed', len(g) == stf['n'])
            chk(f'{name} fold{fid} games recomputed', g['gid'].nunique() == stf['n_games'])
            chk(f'{name} fold{fid} brier recomputed',
                close(eg['effect'], stf['delta_brier'], atol=1e-12)
                and close(eg['ci'][0], stf['delta_brier_ci'][0], atol=1e-12)
                and close(eg['ci'][1], stf['delta_brier_ci'][1], atol=1e-12))
            chk(f'{name} fold{fid} logloss recomputed',
                close(elg['effect'], stf['delta_logloss'], atol=1e-12))
            chk(f'{name} fold{fid} game-equal recomputed',
                close(g.groupby('gid')['d_brier'].mean().mean(),
                      stf['game_equal_mean_delta_brier'], atol=1e-12))
        # per-combo descriptives (all combos in sample; non-PRA has 3)
        for combo in sub['combo'].unique():
            g = sub[sub['combo'] == combo]
            eg = S.cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['gid'].to_numpy())
            combo_key = 'NFL_REC' if combo == 'REC' else combo
            stc = res['combo_descriptive'][combo_key]
            chk(f'{name} combo {combo_key} recomputed',
                close(eg['effect'], stc['delta_brier'], atol=1e-12)
                and close(eg['ci'][0], stc['delta_brier_ci'][0], atol=1e-12)
                and close(eg['ci'][1], stc['delta_brier_ci'][1], atol=1e-12)
                and len(g) == stc['n'] and g['gid'].nunique() == stc['n_games'])
        # event descriptives and empirical baseline
        eall = S.cluster_boot_mean_diff(sub['d_all3_brier'].to_numpy(), sub['gid'].to_numpy())
        ege2 = S.cluster_boot_mean_diff(sub['d_ge2_brier'].to_numpy(), sub['gid'].to_numpy())
        eemp = S.cluster_boot_mean_diff(sub['d_emp_brier'].to_numpy(), sub['gid'].to_numpy())
        chk(f'{name} all3 event recomputed',
            close(eall['effect'], desc['delta_all3_brier']['effect'], atol=1e-12)
            and close(eall['ci'][0], desc['delta_all3_brier']['ci'][0], atol=1e-12)
            and close(eall['ci'][1], desc['delta_all3_brier']['ci'][1], atol=1e-12))
        chk(f'{name} ge2 event recomputed',
            close(ege2['effect'], desc['delta_ge2_brier']['effect'], atol=1e-12)
            and close(ege2['ci'][0], desc['delta_ge2_brier']['ci'][0], atol=1e-12)
            and close(ege2['ci'][1], desc['delta_ge2_brier']['ci'][1], atol=1e-12))
        chk(f'{name} training-empirical baseline recomputed',
            close(eemp['effect'], desc['vs_train_empirical']['effect'], atol=1e-12)
            and close(eemp['ci'][0], desc['vs_train_empirical']['ci'][0], atol=1e-12)
            and close(eemp['ci'][1], desc['vs_train_empirical']['ci'][1], atol=1e-12))
        freq = np.bincount(sub['idx'].to_numpy(), minlength=8) / len(sub)
        chk(f'{name} realized cell freq recomputed',
            float(np.max(np.abs(freq - np.array(desc['empirical_cell_freq'])))) < 1e-12)
        chk(f'{name} marginal rates recomputed',
            abs(sub['y1'].mean() - desc['marginal_over_rates']['m1_realized']) < 1e-12
            and abs(sub['p1'].mean() - desc['marginal_over_rates']['m1_mean_p']) < 1e-12
            and abs(sub['y2'].mean() - desc['marginal_over_rates']['m2_realized']) < 1e-12
            and abs(sub['p2'].mean() - desc['marginal_over_rates']['m2_mean_p']) < 1e-12
            and abs(sub['y3'].mean() - desc['marginal_over_rates']['m3_realized']) < 1e-12
            and abs(sub['p3'].mean() - desc['marginal_over_rates']['m3_mean_p']) < 1e-12)
        # ledger row match
        lrow = [r for r in led_rows if r['variant'] == name]
        chk(f'{name} ledger row exists', len(lrow) == 1, len(lrow))
        if lrow:
            lr = lrow[0]
            chk(f'{name} ledger matches effect/CI/n',
                close(lr['effect'], stored['effect'], atol=1e-12)
                and close(lr['ci'][0], stored['ci'][0], atol=1e-12)
                and close(lr['ci'][1], stored['ci'][1], atol=1e-12)
                and lr['n'] == stored['n'])
            chk(f'{name} ledger CI strictly contains effect',
                lr['ci'][0] < lr['effect'] < lr['ci'][1])

    # Holm recomputation
    import itertools
    order = np.argsort(recomputed_ps)
    holm = np.empty(3)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, min(1.0, (3 - rank) * recomputed_ps[idx]))
        holm[idx] = running
    names = list(look_defs.keys())
    chk('Holm p recomputed all matches',
        all(close(holm[i], res['looks'][names[i]]['holm_p'], rtol=1e-9, atol=1e-15) for i in range(3)))

    # all-sports pooled descriptive
    pool = pd.concat([tests['PRA'], tests['NFL_REC']], ignore_index=True)
    pool['cluster'] = pool['sport'].astype(str) + '|' + pool['gid'].astype(str)
    ep = S.cluster_boot_mean_diff(pool['d_brier'].to_numpy(), pool['cluster'].to_numpy())
    epl = S.cluster_boot_mean_diff(pool['d_ll'].to_numpy(), pool['cluster'].to_numpy())
    ap = res['all_sports_pooled']
    chk('all-sports pooled recomputed',
        close(ep['effect'], ap['delta_brier'], atol=1e-12)
        and close(ep['ci'][0], ap['delta_brier_ci'][0], atol=1e-12)
        and close(ep['ci'][1], ap['delta_brier_ci'][1], atol=1e-12)
        and close(epl['effect'], ap['delta_logloss'], atol=1e-12)
        and len(pool) == ap['n'] and pool['cluster'].nunique() == ap['n_clusters'])

    # report / queue / backlog checks
    chk('REPORT exists', rep.exists() and rep.stat().st_size > 2000)
    rep_lines = [ln for ln in rep.read_text().splitlines() if ln.strip()]
    chk('REPORT final line starts VERDICT_SUMMARY', rep_lines[-1].startswith('VERDICT_SUMMARY:'))
    chk('REPORT final line has confidence', 'confidence:' in rep_lines[-1])
    chk('REPORT states no real Kalshi comparison',
        '0 real-Kalshi comparisons' in rep.read_text())
    q = (HERE.parent / 'IDEA_QUEUE.md').read_text()
    chk('IDEA_QUEUE has round 546 DONE', 'ROUND 546 (2026-12-26 PT) DONE' in q)
    chk('IDEA_QUEUE has sample id', 'trivariate_copula_same_player_fs_wf_2023_2026' in q)
    bl = (ROOT / 'research' / 'codex_buckwild_2026-11-17' / 'BLAINE_IDEA_BACKLOG.md').read_text()
    chk('backlog has round 546 sample id', 'trivariate_copula_same_player_fs_wf_2023_2026' in bl)
    chk('backlog has round 546 heading', 'round 546' in bl)

    npass = sum(1 for x in CHECKS if x['pass'])
    out = {'round': 546, 'n_checks': len(CHECKS), 'n_pass': npass,
           'all_pass': npass == len(CHECKS), 'checks': CHECKS}
    (HERE / 'verification.json').write_text(json.dumps(out, indent=2))
    print(f'{npass}/{len(CHECKS)} checks PASS')
    if npass != len(CHECKS):
        raise SystemExit(1)


def SAMPLE_ID_IN(res):
    return res.get('sample_id') == 'trivariate_copula_same_player_fs_wf_2023_2026'


if __name__ == '__main__':
    main()
