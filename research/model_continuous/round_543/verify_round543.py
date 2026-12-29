"""Independent verification for round 543.

Re-derives the same-game cross-player cross-market pair table from the three
panels with an independent self-merge construction (market_a < market_b,
pid_a != pid_b), re-fits the training-only copula rho by MLE with an
independent 48-node quadrature, re-scores the three registered looks, re-runs
the game-cluster bootstrap with the stored seed, and checks ledger rows,
counts and no-promotion fields. Writes verification.json.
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
SEED = 20265431
B = 2000
SAMPLE_ID = 'cross_player_cross_market_copula_fs_wf_2023_2026'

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
    n = len(idx)

    def nll(r):
        total = 0.0
        for start in range(0, n, 50000):
            stop = min(start + 50000, n)
            c = cells_cop(pa[start:stop], pb[start:stop], r)
            total += -float(np.sum(np.log(np.clip(
                c[np.arange(stop - start), idx[start:stop]], 1e-12, 1.0))))
        return total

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
    """Independent construction: per-season self-merge on gid with market_a < market_b
    and pid_a != pid_b; orientation A = alphabetically earlier market."""
    parts = []
    for season, sdf in df.groupby('season', sort=False):
        a = sdf.rename(columns={'pid': 'pid_a', 'team': 'team_a', 'p': 'p_a', 'y': 'y_a'})
        b = sdf[['gid', 'market', 'pid', 'team', 'p', 'y']].rename(
            columns={'pid': 'pid_b', 'team': 'team_b', 'p': 'p_b', 'y': 'y_b'})
        m = a.merge(b, on='gid', how='inner', suffixes=('', '_b'))
        m = m[(m['market'] < m['market_b']) & (m['pid_a'] != m['pid_b'])].copy()
        m['market_pair'] = m['market'] + '|' + m['market_b']
        m['relationship'] = np.where(m['team_a'] == m['team_b'], 'same_team', 'opponent')
        m['season'] = season
        parts.append(m)
    m = pd.concat(parts, ignore_index=True)
    dup = m.duplicated(['gid', 'market', 'market_b', 'pid_a', 'pid_b']).sum()
    return m[['gid', 'season', 'market_pair', 'relationship', 'p_a', 'p_b', 'y_a', 'y_b',
              'pid_a', 'pid_b', 'market', 'market_b']], int(dup)


FOLDS = {
    'nba': [(1, '2024-25', ['2023-24']), (2, '2025-26', ['2023-24', '2024-25'])],
    'nhl': [(1, '2024-25', ['2023-24']), (2, '2025-26', ['2023-24', '2024-25']),
            (3, '2026-27', ['2023-24', '2024-25', '2025-26'])],
    'nfl': [(1, '2024', ['2023']), (2, '2025', ['2023', '2024'])],
}
LOOK_NAMES = {
    'nba': 'nba_cross_player_cross_market_joint_brier_copula_minus_indep',
    'nhl': 'nhl_cross_player_cross_market_joint_brier_copula_minus_indep',
    'nfl': 'nfl_cross_player_cross_market_joint_brier_copula_minus_indep',
}
EXPECTED_TOTAL = {'nba': 1504930, 'nhl': 102489, 'nfl': 146591}
EXPECTED_TEST = {'nba': 992483, 'nhl': 79321, 'nfl': 105936}
EXPECTED_GAMES = {'nba': 873, 'nhl': 284, 'nfl': 387}
EXPECTED_RHO_GROUPS = {'nba': 24, 'nhl': 6, 'nfl': 12}
EXPECTED_SHAPE = {'nba': True, 'nhl': False, 'nfl': False}


def main():
    res = json.load(open(OUT / 'result.json'))
    checks = []

    def chk(name, cond, detail=''):
        checks.append({'check': name, 'pass': bool(cond), 'detail': str(detail)})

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
    pairs = {}
    for s in ['nba', 'nhl', 'nfl']:
        pairs[s], dup = build_pairs(rows[s])
        df = pairs[s]
        chk(f'{s}_pair_rows', len(df) == res['counts'][s]['total_pairs'],
            f'{len(df)} vs {res["counts"][s]["total_pairs"]}')
        chk(f'{s}_pair_rows_expected', len(df) == EXPECTED_TOTAL[s], len(df))
        chk(f'{s}_no_duplicate_pair_rows', dup == 0, dup)
        chk(f'{s}_probs_interior',
            bool(((df.p_a > 0) & (df.p_a < 1) & (df.p_b > 0) & (df.p_b < 1)).all()))
        chk(f'{s}_y_binary', bool(df.y_a.isin([0, 1]).all() and df.y_b.isin([0, 1]).all()))
        chk(f'{s}_markets_distinct', bool((df.market != df.market_b).all()))
        chk(f'{s}_players_distinct', bool((df.pid_a != df.pid_b).all()))
        for rel in ['same_team', 'opponent']:
            g = df[df.relationship == rel]
            chk(f'{s}_{rel}_n_total',
                len(g) > 0 and res['descriptive'][s]['by_relationship'][rel]['n'] > 0,
                len(g))

    test_tables = {}
    rho_ok = True
    rho_max_diff = 0.0
    n_rho_groups = 0
    for s in ['nba', 'nhl', 'nfl']:
        saved_rho = {(r['relationship'], r['market_pair'], r['fold']): r['rho']
                     for r in res['rho_fits'][s]}
        chk(f'{s}_rho_group_count', len(saved_rho) == EXPECTED_RHO_GROUPS[s], len(saved_rho))
        for fid, test_season, train_seasons in FOLDS[s]:
            sub = pairs[s]
            train = sub[sub.season.isin(train_seasons)]
            test = sub[sub.season == test_season].copy()
            chk(f'{s}_fold{fid}_disjoint',
                len(set(train.gid) & set(test.gid)) == 0,
                len(set(train.gid) & set(test.gid)))
            parts = []
            for (rel, mp), te in test.groupby(['relationship', 'market_pair'], sort=True):
                tr = train[(train.relationship == rel) & (train.market_pair == mp)]
                if len(tr) == 0 or len(te) == 0:
                    continue
                rho_ref = fit_rho(tr.p_a.to_numpy(), tr.p_b.to_numpy(),
                                  tr.y_a.to_numpy(), tr.y_b.to_numpy())
                rho_saved = saved_rho[(rel, mp, fid)]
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
    chk('rho_groups_total', n_rho_groups == 42, n_rho_groups)

    # independent scipy cross-check on a random sample of copula cells (NBA fold 1)
    s2 = test_tables['nba'][0].sample(250, random_state=13)
    r0 = s2.iloc[0]
    rho0 = float([r for r in res['rho_fits']['nba']
                  if r['relationship'] == r0['relationship']
                  and r['market_pair'] == r0['market_pair']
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
        chk(f'{s}_look_n_expected', len(tl) == EXPECTED_TEST[s], len(tl))
        chk(f'{s}_look_games', tl.gid.nunique() == lk['n_games'], f'{tl.gid.nunique()} vs {lk["n_games"]}')
        chk(f'{s}_look_games_expected', tl.gid.nunique() == EXPECTED_GAMES[s], tl.gid.nunique())
        d = (tl.bc - tl.bi).to_numpy()
        eff, ci, _ = boot(d, tl.gid.to_numpy())
        chk(f'{s}_look_dBrier', abs(eff - lk['delta_brier']) < 1e-9, f'{eff} vs {lk["delta_brier"]}')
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
        meets = bool(lk['delta_brier_ci'][1] < 0 and lk['holm_p'] <= 0.05
                     and all(x < 0 for x in per_fold_signs)
                     and lk['delta_logloss'] < 0)
        chk(f'{s}_shape_criterion_status', meets == EXPECTED_SHAPE[s],
            f'meets={meets} signs={per_fold_signs}')
        for rel in ['same_team', 'opponent']:
            g = tl[tl.relationship == rel]
            saved = res['descriptive'][s]['by_relationship'][rel]
            chk(f'{s}_{rel}_desc_n', len(g) == saved['n'], f'{len(g)} vs {saved["n"]}')
            chk(f'{s}_{rel}_desc_dBrier',
                abs(float((g.bc - g.bi).mean()) - saved['delta_brier']) < 1e-9)
        chk(f'{s}_look_ll_sign', abs(float((tl.lc - tl.li).mean()) - lk['delta_logloss']) < 1e-9)

    ledger = [json.loads(l) for l in open(ROOT / 'research/model_continuous/LOOK_LEDGER.jsonl')
              if l.strip()]
    lrows = [r for r in ledger if r['sample_id'] == SAMPLE_ID]
    chk('ledger_3_rows', len(lrows) == 3, len(lrows))
    chk('ledger_round_543', all(r['round'] == '543' for r in lrows))
    chk('ledger_ids_match',
        sorted(r['variant'] for r in lrows) == sorted(res['looks'].keys()),
        sorted(r['variant'] for r in lrows))
    for r in lrows:
        lk = res['looks'][r['variant']]
        chk(f"ledger_effect_{r['variant']}", abs(r['effect'] - lk['delta_brier']) < 1e-9)
        chk(f"ledger_n_{r['variant']}", r['n'] == lk['n'])

    chk('real_kalshi_zero', res['real_kalshi_comparisons'] == 0)
    chk('held_out_zero', res['held_out_oos'] == 0)
    chk('promotions_zero', res['promotions'] == 0)
    chk('round_543', res['round'] == 543)
    all_tl = pd.concat([pd.concat(test_tables[s], ignore_index=True) for s in ['nba', 'nhl', 'nfl']],
                       ignore_index=True)
    chk('all_sports_pooled_n', len(all_tl) == res['all_sports_pooled']['n'],
        f'{len(all_tl)} vs {res["all_sports_pooled"]["n"]}')
    chk('all_sports_pooled_dBrier',
        abs((all_tl.bc - all_tl.bi).mean() - res['all_sports_pooled']['delta_brier']['effect']) < 1e-9)
    chk('expected_test_rows', all(res['counts'][s]['test_rows'] == EXPECTED_TEST[s]
        for s in ['nba', 'nhl', 'nfl']),
        {s: res['counts'][s]['test_rows'] for s in ['nba', 'nhl', 'nfl']})

    out = {'round': 543, 'n_checks': len(checks),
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
