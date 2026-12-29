"""Independent verification for round 541.

Re-derives the same-player cross-market pair table from the three panels, re-fits
the training-only copula rho by MLE, recomputes the bivariate Gaussian copula
cells with an independent 48-node quadrature (cross-checked against scipy
multivariate_normal.cdf), re-scores the three registered looks, re-runs the
game-cluster bootstrap with the stored seed, and checks ledger rows and counts.
Writes verification.json.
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
SEED = 20261241
B = 2000
SAMPLE_ID = 'cross_market_copula_joint_fs_wf_2023_2026'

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


def load_pairs():
    out = {}
    # NBA
    nba = pd.read_parquet(ROOT / 'research/freebuff_runs/fs_nba_base.parquet',
                          columns=['gid', 'pid', 'season', 'market', 'line', 'nv_over', 'actual'])
    nba['gid'] = nba['gid'].astype(str)
    nba['pid'] = nba['pid'].astype(str)
    nba['season'] = nba['season'].astype(str)
    frames = []
    for a, b, lab in [('player_points', 'player_rebounds', 'PTSxREB'),
                      ('player_points', 'player_assists', 'PTSxAST'),
                      ('player_rebounds', 'player_assists', 'REBxAST')]:
        da = nba[nba.market == a][['gid', 'pid', 'season', 'line', 'nv_over', 'actual']].rename(
            columns={'line': 'la', 'nv_over': 'pa', 'actual': 'aa'})
        db = nba[nba.market == b][['gid', 'pid', 'season', 'line', 'nv_over', 'actual']].rename(
            columns={'line': 'lb', 'nv_over': 'pb', 'actual': 'ab'})
        m = da.merge(db, on=['gid', 'pid', 'season'])
        m['pair'] = lab
        frames.append(m)
    df = pd.concat(frames, ignore_index=True)
    df['ya'] = (df.aa > df.la).astype(int)
    df['yb'] = (df.ab > df.lb).astype(int)
    out['nba'] = df

    # NHL
    nhl = pd.read_parquet(ROOT / 'research/freebuff_runs/fs_nhl_contracts_features.parquet',
                          columns=['gid', 'pid', 'season', 'market', 'line', 'modal', 'market_p', 'actual'])
    nhl = nhl[nhl.modal == True].copy()
    nhl['gid'] = nhl['gid'].astype(str)
    nhl['pid'] = nhl['pid'].astype(str)
    nhl['season'] = nhl['season'].astype(str)
    da = nhl[nhl.market == 'player_points'][['gid', 'pid', 'season', 'line', 'market_p', 'actual']].rename(
        columns={'line': 'la', 'market_p': 'pa', 'actual': 'aa'})
    db = nhl[nhl.market == 'player_shots_on_goal'][['gid', 'pid', 'season', 'line', 'market_p', 'actual']].rename(
        columns={'line': 'lb', 'market_p': 'pb', 'actual': 'ab'})
    m = da.merge(db, on=['gid', 'pid', 'season'])
    m['pair'] = 'PTSxSOG'
    m['ya'] = (m.aa > m.la).astype(int)
    m['yb'] = (m.ab > m.lb).astype(int)
    out['nhl'] = m

    # NFL
    nfl = pd.read_parquet(ROOT / 'research/freebuff_runs/fs_nfl_contracts_features.parquet',
                          columns=['gid', 'pid', 'season', 'market', 'line', 'modal', 'market_p', 'actual'])
    nfl = nfl[nfl.modal == True].copy()
    nfl['gid'] = nfl['gid'].astype(str)
    nfl['pid'] = nfl['pid'].astype(str)
    nfl['season'] = nfl['season'].astype(int)
    frames = []
    for a, b, lab in [('player_receptions', 'player_reception_yds', 'RECxRECYDS'),
                      ('player_receptions', 'player_rush_yds', 'RECxRUSHYDS'),
                      ('player_reception_yds', 'player_rush_yds', 'RECYDSxRUSHYDS')]:
        da = nfl[nfl.market == a][['gid', 'pid', 'season', 'line', 'market_p', 'actual']].rename(
            columns={'line': 'la', 'market_p': 'pa', 'actual': 'aa'})
        db = nfl[nfl.market == b][['gid', 'pid', 'season', 'line', 'market_p', 'actual']].rename(
            columns={'line': 'lb', 'market_p': 'pb', 'actual': 'ab'})
        m = da.merge(db, on=['gid', 'pid', 'season'])
        m['pair'] = lab
        frames.append(m)
    df = pd.concat(frames, ignore_index=True)
    df['ya'] = (df.aa > df.la).astype(int)
    df['yb'] = (df.ab > df.lb).astype(int)
    out['nfl'] = df
    return out


FOLDS = {
    'nba': [(1, '2024-25', ['2023-24']), (2, '2025-26', ['2023-24', '2024-25'])],
    'nhl': [(1, '2024-25', ['2023-24']), (2, '2025-26', ['2023-24', '2024-25']),
            (3, '2026-27', ['2023-24', '2024-25', '2025-26'])],
    'nfl': [(1, 2024, [2023]), (2, 2025, [2023, 2024])],
}
PRIMARY = {'nba': ['PTSxREB', 'PTSxAST', 'REBxAST'], 'nhl': ['PTSxSOG'], 'nfl': ['RECxRECYDS']}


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

    pairs = load_pairs()
    chk('nba_pair_rows', len(pairs['nba']) == 55293, len(pairs['nba']))
    chk('nhl_pair_rows', len(pairs['nhl']) == 5649, len(pairs['nhl']))
    chk('nfl_pair_rows', len(pairs['nfl']) == 10001, len(pairs['nfl']))
    chk('all_probs_interior',
        all(((pairs[s].pa > 0) & (pairs[s].pa < 1) & (pairs[s].pb > 0) & (pairs[s].pb < 1)).all()
            for s in pairs))

    # fold disjointness + rho reproduction
    test_tables = {}
    rho_ok = True
    rho_max_diff = 0.0
    for s in ['nba', 'nhl', 'nfl']:
        saved_rho = {(r['pair'], r['fold']): r['rho'] for r in res['rho_fits'][s]}
        for fid, test_season, train_seasons in FOLDS[s]:
            sub = pairs[s]
            train = sub[sub.season.isin(train_seasons)]
            test = sub[sub.season == test_season].copy()
            chk(f'{s}_fold{fid}_disjoint',
                len(set(train.gid) & set(test.gid)) == 0,
                len(set(train.gid) & set(test.gid)))
            for pair in sub.pair.unique():
                tr = train[train.pair == pair]
                te = test[test.pair == pair]
                if len(tr) == 0 or len(te) == 0:
                    continue
                rho_ref = fit_rho(tr.pa.to_numpy(), tr.pb.to_numpy(),
                                  tr.ya.to_numpy(), tr.yb.to_numpy())
                rho_saved = saved_rho[(pair, fid)]
                diff = abs(rho_ref - rho_saved)
                rho_max_diff = max(rho_max_diff, diff)
                if diff > 1e-4:
                    rho_ok = False
                pa = te.pa.to_numpy()
                pb = te.pb.to_numpy()
                idx = idx_of(te.ya.to_numpy(), te.yb.to_numpy())
                cc = cells_cop(pa, pb, rho_saved)
                ci = cells_ind(pa, pb)
                oh = np.eye(4)[idx]
                te['bc'] = np.sum((cc - oh) ** 2, 1)
                te['bi'] = np.sum((ci - oh) ** 2, 1)
                te['lc'] = -np.log(np.clip(cc[np.arange(len(idx)), idx], 1e-6, 1 - 1e-6))
                te['li'] = -np.log(np.clip(ci[np.arange(len(idx)), idx], 1e-6, 1 - 1e-6))
                te['fold'] = fid
                test_tables.setdefault(s, []).append(te)
    chk('rho_reproduced', rho_ok, f'max_diff={rho_max_diff:.2e}')

    # independent scipy cross-check on a random sample of copula cells
    rng = np.random.default_rng(13)
    sub = test_tables['nba'][0]
    sub = sub[sub.pair == 'PTSxREB'].sample(250, random_state=13)
    rho0 = float([r for r in res['rho_fits']['nba']
                  if r['pair'] == 'PTSxREB' and r['fold'] == 1][0]['rho'])
    approx = cells_cop(sub.pa.to_numpy(), sub.pb.to_numpy(), rho0)[:, 0]
    exact = np.array([_stats.multivariate_normal.cdf(
        [ndtri(pa), ndtri(pb)], mean=[0, 0], cov=[[1, rho0], [rho0, 1]])
        for pa, pb in zip(sub.pa, sub.pb)])
    max_scipy_err = float(np.max(np.abs(approx - exact)))
    chk('copula_vs_scipy_max_err_lt_1e6', max_scipy_err < 1e-6, max_scipy_err)

    for s in ['nba', 'nhl', 'nfl']:
        tl = pd.concat(test_tables[s], ignore_index=True)
        prim = tl[tl.pair.isin(PRIMARY[s])]
        name = {'nba': 'nba_pairs_joint_brier_copula_minus_indep',
                'nhl': 'nhl_points_sog_joint_brier_copula_minus_indep',
                'nfl': 'nfl_rec_recyds_joint_brier_copula_minus_indep'}[s]
        lk = res['looks'][name]
        chk(f'{s}_look_n', len(prim) == lk['n'], f'{len(prim)} vs {lk["n"]}')
        d = (prim.bc - prim.bi).to_numpy()
        eff, ci, _ = boot(d, prim.gid.to_numpy())
        chk(f'{s}_look_dBrier', abs(eff - lk['delta_brier']) < 1e-9, f'{eff} vs {lk["delta_brier"]}')
        chk(f'{s}_look_ci', abs(ci[0] - lk['delta_brier_ci'][0]) < 1e-9 and
            abs(ci[1] - lk['delta_brier_ci'][1]) < 1e-9, f'{ci} vs {lk["delta_brier_ci"]}')
        chk(f'{s}_look_brier_copula', abs(prim.bc.mean() - lk['brier_copula']) < 1e-9)
        chk(f'{s}_look_brier_indep', abs(prim.bi.mean() - lk['brier_indep']) < 1e-9)
        chk(f'{s}_look_ll', abs(prim.lc.mean() - lk['ll_copula']) < 1e-9 and
            abs(prim.li.mean() - lk['ll_indep']) < 1e-9)
        chk(f'{s}_look_ci_negative', lk['delta_brier_ci'][1] < 0, lk['delta_brier_ci'])
        chk(f'{s}_look_holm', lk['holm_p'] < 0.05, lk['holm_p'])
        chk(f'{s}_look_sign_negative', lk['delta_brier'] < 0, lk['delta_brier'])
        # per-fold sign
        per_fold_signs = []
        for fid in tl.fold.unique():
            g = prim[prim.fold == fid]
            if len(g):
                per_fold_signs.append(float((g.bc - g.bi).mean()))
        chk(f'{s}_all_folds_negative', all(x < 0 for x in per_fold_signs), per_fold_signs)

    # ledger rows
    ledger = [json.loads(l) for l in open(ROOT / 'research/model_continuous/LOOK_LEDGER.jsonl')
              if l.strip()]
    rows = [r for r in ledger if r['sample_id'] == SAMPLE_ID]
    chk('ledger_3_rows', len(rows) == 3, len(rows))
    chk('ledger_round_541', all(r['round'] == '541' for r in rows))
    chk('ledger_ids_match',
        sorted(r['variant'] for r in rows) == sorted(res['looks'].keys()),
        sorted(r['variant'] for r in rows))
    for r in rows:
        lk = res['looks'][r['variant']]
        chk(f"ledger_effect_{r['variant']}", abs(r['effect'] - lk['delta_brier']) < 1e-9)
        chk(f"ledger_n_{r['variant']}", r['n'] == lk['n'])

    # counts / no-promotion fields
    chk('real_kalshi_zero', res['real_kalshi_comparisons'] == 0)
    chk('held_out_zero', res['held_out_oos'] == 0)
    chk('promotions_zero', res['promotions'] == 0)
    chk('round_541', res['round'] == 541)
    # pooled descriptive recompute
    prim_all = pd.concat([
        pd.concat(test_tables['nba'], ignore_index=True).query("pair in @PRIMARY['nba']"),
        pd.concat(test_tables['nhl'], ignore_index=True).query("pair in @PRIMARY['nhl']"),
        pd.concat(test_tables['nfl'], ignore_index=True).query("pair in @PRIMARY['nfl']"),
    ], ignore_index=True)
    chk('all_sports_pooled_n', len(prim_all) == res['all_sports_pooled']['n'],
        f'{len(prim_all)} vs {res["all_sports_pooled"]["n"]}')
    chk('all_sports_pooled_dBrier',
        abs((prim_all.bc - prim_all.bi).mean() - res['all_sports_pooled']['delta_brier']['effect']) < 1e-9)

    out = {'round': 541, 'n_checks': len(checks),
           'n_pass': int(sum(c['pass'] for c in checks)),
           'all_pass': bool(all(c['pass'] for c in checks)), 'checks': checks}
    with open(OUT / 'verification.json', 'w') as f:
        json.dump(out, f, indent=2)
    print(f"{out['n_pass']}/{out['n_checks']} checks PASS", flush=True)
    for c in checks:
        if not c['pass']:
            print('FAIL:', c, flush=True)
    assert out['all_pass']


if __name__ == '__main__':
    main()
