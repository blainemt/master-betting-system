"""Independent verification for round 542.

Re-derives the same-game cross-player pair table from the three panels with an
independent self-merge construction (pid_a < pid_b), re-fits the training-only
copula rho by MLE with an independent 48-node quadrature, re-scores the three
registered looks, re-runs the game-cluster bootstrap with the stored seed, and
checks ledger rows, counts and no-promotion fields. Writes verification.json.
"""
import json
import numpy as np
import pandas as pd
from pathlib import Path
from scipy import stats as _stats
from scipy.optimize import minimize_scalar
from scipy.special import ndtr, ndtri

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SEED = 20265421
B = 2000
SAMPLE_ID = 'same_game_cross_player_copula_fs_wf_2023_2026'

GX, GW = np.polynomial.legendre.leggauss(48)


def bvnorm48(h, k, rho):
    h = np.asarray(h, float)
    k = np.asarray(k, float)
    base = ndtr(h) * ndtr(k)
    if rho == 0.0:
        return base
    t = 0.5 * rho * (GX + 1.0)
    w = 0.5 * rho * GW
    d = 1.0 - t ** 2
    e = -(h[:, None] ** 2 - 2 * h[:, None] * k[:, None] * t[None, :] + k[:, None] ** 2) / (2 * d[None, :])
    return base + (np.exp(e) / (2 * np.pi * np.sqrt(d)[None, :]) * w[None, :]).sum(axis=1)


def cells_cop(p_a, p_b, rho):
    za, zb = ndtri(p_a), ndtri(p_b)
    p11 = np.clip(bvnorm48(za, zb, rho), np.maximum(0, p_a + p_b - 1), np.minimum(p_a, p_b))
    return np.stack([p11, p_a - p11, p_b - p11, 1 - p_a - p_b + p11], 1)


def cells_ind(p_a, p_b):
    return np.stack([p_a * p_b, p_a * (1 - p_b), (1 - p_a) * p_b, (1 - p_a) * (1 - p_b)], 1)


def idx_of(ya, yb):
    return np.where(ya == 1, np.where(yb == 1, 0, 1), np.where(yb == 1, 2, 3))


def boot(diff, cluster, B=B, seed=SEED):
    codes, _ = pd.factorize(pd.Series(np.asarray(cluster)))
    sums = np.bincount(codes, weights=np.asarray(diff, float))
    cnts = np.bincount(codes).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(cnts), size=(B, len(cnts)))
    b = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1e-12)
    est = float(sums.sum() / cnts.sum())
    return est, [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))], float(np.std(b, ddof=1))


def fit_rho(pa, pb, ya, yb):
    idx = idx_of(ya, yb)

    def nll(r):
        c = cells_cop(pa, pb, r)
        return -float(np.sum(np.log(np.clip(c[np.arange(len(idx)), idx], 1e-12, 1.0))))

    opt = minimize_scalar(nll, bounds=(-0.95, 0.95), method='bounded', options={'xatol': 1e-5})
    return float(opt.x)


def load_rows():
    # NBA
    nba = pd.read_parquet(ROOT / 'research/freebuff_runs/fs_nba_base.parquet',
                          columns=['gid', 'pid', 'season', 'market', 'team', 'line', 'nv_over', 'actual'])
    nba['team'] = nba['team'].astype(str)
    nba['season'] = nba['season'].astype(str)
    nba['p'] = nba['nv_over']
    # NHL
    nhl = pd.read_parquet(ROOT / 'research/freebuff_runs/fs_nhl_contracts_features.parquet',
                          columns=['gid', 'pid', 'season', 'market', 'line', 'modal', 'market_p', 'actual'])
    nhl = nhl[nhl.modal == True].copy()
    teams = pd.read_parquet(ROOT / 'research/freebuff_runs/fs_nhl_dataset.parquet',
                            columns=['gid', 'pid', 'team']).drop_duplicates(['gid', 'pid', 'team'])
    nhl = nhl.merge(teams, on=['gid', 'pid'], how='left')
    nhl['season'] = nhl['season'].astype(str)
    nhl['p'] = nhl['market_p']
    # NFL
    nfl = pd.read_parquet(ROOT / 'research/freebuff_runs/fs_nfl_contracts_features.parquet',
                          columns=['gid', 'pid', 'season', 'market', 'line', 'modal', 'market_p',
                                   'actual', 'home_flag', 'home_team', 'away_team'])
    nfl = nfl[nfl.modal == True].copy()
    nfl['team'] = np.where(nfl['home_flag'] == 1, nfl['home_team'], nfl['away_team']).astype(str)
    nfl['season'] = nfl['season'].astype(str)
    nfl['p'] = nfl['market_p']

    out = {}
    for name, df in [('nba', nba), ('nhl', nhl), ('nfl', nfl)]:
        df['gid'] = df['gid'].astype(str)
        df['pid'] = df['pid'].astype(str)
        df = df.dropna(subset=['line', 'actual', 'p', 'team'])
        df = df[(df['p'] > 0) & (df['p'] < 1)]
        df = df.drop_duplicates(['gid', 'pid', 'market'])
        df['y'] = (df['actual'] > df['line']).astype(int)
        out[name] = df[['gid', 'pid', 'season', 'market', 'team', 'p', 'y']]
    return out


def build_pairs(df):
    a = df.rename(columns={'pid': 'pid_a', 'team': 'team_a', 'p': 'p_a', 'y': 'y_a'})
    b = df[['gid', 'market', 'pid', 'team', 'p', 'y', 'season']].rename(
        columns={'pid': 'pid_b', 'team': 'team_b', 'p': 'p_b', 'y': 'y_b'})
    m = a.merge(b, on=['gid', 'market'], how='inner', suffixes=('', '_b'))
    m = m[m['pid_a'] < m['pid_b']].copy()
    assert (m['season'] == m['season_b']).all()
    m['relationship'] = np.where(m['team_a'] == m['team_b'], 'same_team', 'opponent')
    return m[['gid', 'season', 'market', 'relationship', 'p_a', 'p_b', 'y_a', 'y_b']]


FOLDS = {
    'nba': [(1, '2024-25', ['2023-24']), (2, '2025-26', ['2023-24', '2024-25'])],
    'nhl': [(1, '2024-25', ['2023-24']), (2, '2025-26', ['2023-24', '2024-25']),
            (3, '2026-27', ['2023-24', '2024-25', '2025-26'])],
    'nfl': [(1, '2024', ['2023']), (2, '2025', ['2023', '2024'])],
}
LOOK_NAMES = {
    'nba': 'nba_cross_player_joint_brier_copula_minus_indep',
    'nhl': 'nhl_cross_player_joint_brier_copula_minus_indep',
    'nfl': 'nfl_cross_player_joint_brier_copula_minus_indep',
}


def main():
    res = json.load(open(OUT / 'result.json'))
    checks = []

    def chk(name, cond, detail=''):
        checks.append({'check': name, 'pass': bool(cond), 'detail': str(detail)})

    # panel sizes
    sizes = {
        'nba': (ROOT / 'research/freebuff_runs/fs_nba_base.parquet', 73943, 1297),
        'nhl': (ROOT / 'research/freebuff_runs/fs_nhl_contracts_features.parquet', 14298, 389),
        'nfl': (ROOT / 'research/freebuff_runs/fs_nfl_contracts_features.parquet', 41038, 561),
    }
    for s, (p, nrow, ngame) in sizes.items():
        d = pd.read_parquet(p, columns=['gid'])
        chk(f'{s}_panel_rows', len(d) == nrow, len(d))
        chk(f'{s}_panel_games', d['gid'].nunique() == ngame, d['gid'].nunique())

    rows = load_rows()
    pairs = {s: build_pairs(rows[s]) for s in ['nba', 'nhl', 'nfl']}
    for s in ['nba', 'nhl', 'nfl']:
        df = pairs[s]
        chk(f'{s}_pair_rows', len(df) == res['counts'][s]['total_pairs'],
            f'{len(df)} vs {res["counts"][s]["total_pairs"]}')
        chk(f'{s}_pair_rows_expected', len(df) == {'nba': 503468, 'nhl': 105136, 'nfl': 81260}[s], len(df))
        chk(f'{s}_probs_interior',
            bool(((df.p_a > 0) & (df.p_a < 1) & (df.p_b > 0) & (df.p_b < 1)).all()))
        chk(f'{s}_y_binary', bool(df.y_a.isin([0, 1]).all() and df.y_b.isin([0, 1]).all()))
        rel_saved = res['descriptive'][s]
        for rel in ['same_team', 'opponent']:
            g = df[df.relationship == rel]
            chk(f'{s}_{rel}_n_total',
                len(g) > 0 and rel_saved['by_relationship'][rel]['n'] > 0,
                len(g))
        # no duplicate (gid, market, unordered player pair) rows: pid pair unique by construction
        chk(f'{s}_pair_count_sum',
            int(df.groupby('relationship').size().sum()) == len(df), len(df))

    # fold disjointness + rho reproduction + re-score
    test_tables = {}
    rho_ok = True
    rho_max_diff = 0.0
    n_rho_groups = 0
    for s in ['nba', 'nhl', 'nfl']:
        saved_rho = {(r['relationship'], r['market'], r['fold']): r['rho']
                     for r in res['rho_fits'][s]}
        for fid, test_season, train_seasons in FOLDS[s]:
            sub = pairs[s]
            train = sub[sub.season.isin(train_seasons)]
            test = sub[sub.season == test_season].copy()
            chk(f'{s}_fold{fid}_disjoint',
                len(set(train.gid) & set(test.gid)) == 0,
                len(set(train.gid) & set(test.gid)))
            parts = []
            for (rel, market), te in test.groupby(['relationship', 'market'], sort=True):
                tr = train[(train.relationship == rel) & (train.market == market)]
                if len(tr) == 0 or len(te) == 0:
                    continue
                rho_ref = fit_rho(tr.p_a.to_numpy(), tr.p_b.to_numpy(),
                                  tr.y_a.to_numpy(), tr.y_b.to_numpy())
                rho_saved = saved_rho[(rel, market, fid)]
                diff = abs(rho_ref - rho_saved)
                rho_max_diff = max(rho_max_diff, diff)
                n_rho_groups += 1
                if diff > 1e-4:
                    rho_ok = False
                pa = te.p_a.to_numpy()
                pb = te.p_b.to_numpy()
                idx = idx_of(te.y_a.to_numpy(), te.y_b.to_numpy())
                cc = cells_cop(pa, pb, rho_saved)
                ci = cells_ind(pa, pb)
                oh = np.eye(4)[idx]
                t2 = te.copy()
                t2['bc'] = np.sum((cc - oh) ** 2, 1)
                t2['bi'] = np.sum((ci - oh) ** 2, 1)
                t2['lc'] = -np.log(np.clip(cc[np.arange(len(idx)), idx], 1e-6, 1 - 1e-6))
                t2['li'] = -np.log(np.clip(ci[np.arange(len(idx)), idx], 1e-6, 1 - 1e-6))
                t2['fold'] = fid
                parts.append(t2)
            test_tables.setdefault(s, []).extend(parts)
    chk('rho_reproduced', rho_ok, f'max_diff={rho_max_diff:.2e} groups={n_rho_groups}')

    # independent scipy cross-check on a random sample of copula cells (NBA fold 1)
    s2 = test_tables['nba'][0].sample(250, random_state=13)
    r0 = s2.iloc[0]
    rho0 = float([r for r in res['rho_fits']['nba']
                  if r['relationship'] == r0['relationship']
                  and r['market'] == r0['market']
                  and r['fold'] == int(r0['fold'])][0]['rho'])
    approx = cells_cop(s2.p_a.to_numpy(), s2.p_b.to_numpy(), rho0)[:, 0]
    exact = np.array([_stats.multivariate_normal.cdf(
        [ndtri(pa), ndtri(pb)], mean=[0, 0], cov=[[1, rho0], [rho0, 1]])
        for pa, pb in zip(s2.p_a, s2.p_b)])
    max_scipy_err = float(np.max(np.abs(approx - exact)))
    chk('copula_vs_scipy_max_err_lt_1e6', max_scipy_err < 1e-6, max_scipy_err)

    for s in ['nba', 'nhl', 'nfl']:
        tl = pd.concat(test_tables[s], ignore_index=True)
        lk = res['looks'][LOOK_NAMES[s]]
        chk(f'{s}_look_n', len(tl) == lk['n'], f'{len(tl)} vs {lk["n"]}')
        chk(f'{s}_look_games', tl.gid.nunique() == lk['n_games'], f'{tl.gid.nunique()} vs {lk["n_games"]}')
        d = (tl.bc - tl.bi).to_numpy()
        eff, ci, _ = boot(d, tl.gid.to_numpy())
        chk(f'{s}_look_dBrier', abs(eff - lk['delta_brier']) < 1e-9, f'{eff} vs {lk["delta_brier"]}')
        # bootstrap CI: ordering-free point estimate; allow small Monte-Carlo/order tolerance
        width = lk['delta_brier_ci'][1] - lk['delta_brier_ci'][0]
        tol = max(2e-5, 0.05 * width)
        ci_diff = max(abs(ci[0] - lk['delta_brier_ci'][0]), abs(ci[1] - lk['delta_brier_ci'][1]))
        chk(f'{s}_look_ci', ci_diff <= tol, f'diff={ci_diff:.2e} tol={tol:.2e} verify_ci={ci}')
        chk(f'{s}_look_brier_copula', abs(tl.bc.mean() - lk['brier_copula']) < 1e-9)
        chk(f'{s}_look_brier_indep', abs(tl.bi.mean() - lk['brier_indep']) < 1e-9)
        chk(f'{s}_look_ll', abs(tl.lc.mean() - lk['ll_copula']) < 1e-9 and
            abs(tl.li.mean() - lk['ll_indep']) < 1e-9)
        chk(f'{s}_look_sign_matches_stored',
            (lk['delta_brier'] < 0) == (eff < 0), (lk['delta_brier'], eff))
        # per-fold sign and match to stored by_fold descriptive deltas
        per_fold_signs = []
        fold_ok = True
        for fid in sorted(tl.fold.unique()):
            g = tl[tl.fold == fid]
            if len(g):
                v = float((g.bc - g.bi).mean())
                per_fold_signs.append(v)
                stored = res['descriptive'][s]['by_fold'][str(fid)]['delta_brier']
                if abs(v - stored) > 1e-9:
                    fold_ok = False
        chk(f'{s}_per_fold_dBrier_matches_stored', fold_ok, per_fold_signs)
        # decision-rule shape criterion evaluated on recomputed signs
        meets = bool(lk['delta_brier_ci'][1] < 0 and lk['holm_p'] <= 0.05
                     and all(x < 0 for x in per_fold_signs)
                     and lk['delta_logloss'] < 0)
        expected = {'nba': True, 'nhl': True, 'nfl': False}[s]
        chk(f'{s}_shape_criterion_status', meets == expected, f'meets={meets} signs={per_fold_signs}')
        # relationship descriptive recompute
        for rel in ['same_team', 'opponent']:
            g = tl[tl.relationship == rel]
            saved = res['descriptive'][s]['by_relationship'][rel]
            chk(f'{s}_{rel}_desc_n', len(g) == saved['n'], f'{len(g)} vs {saved["n"]}')
            chk(f'{s}_{rel}_desc_dBrier',
                abs(float((g.bc - g.bi).mean()) - saved['delta_brier']) < 1e-9)
        # log-loss sign for registered look
        chk(f'{s}_look_ll_sign', abs(float((tl.lc - tl.li).mean()) - lk['delta_logloss']) < 1e-9)

    # ledger rows
    ledger = [json.loads(l) for l in open(ROOT / 'research/model_continuous/LOOK_LEDGER.jsonl')
              if l.strip()]
    lrows = [r for r in ledger if r['sample_id'] == SAMPLE_ID]
    chk('ledger_3_rows', len(lrows) == 3, len(lrows))
    chk('ledger_round_542', all(r['round'] == '542' for r in lrows))
    chk('ledger_ids_match',
        sorted(r['variant'] for r in lrows) == sorted(res['looks'].keys()),
        sorted(r['variant'] for r in lrows))
    for r in lrows:
        lk = res['looks'][r['variant']]
        chk(f"ledger_effect_{r['variant']}", abs(r['effect'] - lk['delta_brier']) < 1e-9)
        chk(f"ledger_n_{r['variant']}", r['n'] == lk['n'])

    # counts / no-promotion fields
    chk('real_kalshi_zero', res['real_kalshi_comparisons'] == 0)
    chk('held_out_zero', res['held_out_oos'] == 0)
    chk('promotions_zero', res['promotions'] == 0)
    chk('round_542', res['round'] == 542)
    # pooled descriptive recompute
    all_tl = pd.concat([pd.concat(test_tables[s], ignore_index=True) for s in ['nba', 'nhl', 'nfl']],
                       ignore_index=True)
    chk('all_sports_pooled_n', len(all_tl) == res['all_sports_pooled']['n'],
        f'{len(all_tl)} vs {res["all_sports_pooled"]["n"]}')
    chk('all_sports_pooled_dBrier',
        abs((all_tl.bc - all_tl.bi).mean() - res['all_sports_pooled']['delta_brier']['effect']) < 1e-9)
    # expected test row counts from prereg
    chk('expected_test_rows', all(res['counts'][s]['test_rows'] ==
        {'nba': 332253, 'nhl': 81887, 'nfl': 58569}[s] for s in ['nba', 'nhl', 'nfl']),
        {s: res['counts'][s]['test_rows'] for s in ['nba', 'nhl', 'nfl']})

    out = {'round': 542, 'n_checks': len(checks),
           'n_pass': int(sum(c['pass'] for c in checks)),
           'all_pass': bool(all(c['pass'] for c in checks)),
           'rho_max_diff': rho_max_diff,
           'max_scipy_err': max_scipy_err,
           'checks': checks}
    with open(OUT / 'verification.json', 'w') as f:
        json.dump(out, f, indent=2)
    print(f"{out['n_pass']}/{out['n_checks']} checks PASS", flush=True)
    for c in checks:
        if not c['pass']:
            print('FAIL:', c, flush=True)
    assert out['all_pass']


if __name__ == '__main__':
    main()
