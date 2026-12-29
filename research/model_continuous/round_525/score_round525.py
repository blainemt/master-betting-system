"""Round 525: full-season multi-season walk-forward test of the implied
yards-per-reception cross-market factor (ypr1, Scout #217) on NFL receptions
and receiving-yards props (bookmaker-close proxy).

Read-only on research/freebuff_runs/fs_nfl_contracts_features.parquet.
Writes result.json under round_525 only and registers 3 looks in LOOK_LEDGER.
"""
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

SEED = 20261229
B = 2000
YPR_CENTER = 9.50
YPR_SCALE = 1.00
SAMPLE_ID = 'nfl_rec_floor_ypr_fs_wf_2023_2025'
POS_COLS = ['is_wr', 'is_te', 'is_rb']
FOLDS = [('2024', ['2023']), ('2025', ['2023', '2024'])]


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def fit_logistic(X, y, max_iter=80, tol=1e-9):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    beta = np.zeros(X.shape[1])
    beta[0] = np.log(max(y.mean(), 1e-6) / max(1 - y.mean(), 1e-6))
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -25, 25)
        p = 1.0 / (1.0 + np.exp(-eta))
        w = np.maximum(p * (1 - p), 1e-9)
        g = X.T @ (y - p)
        H = X.T @ (X * w[:, None])
        step = np.linalg.solve(H + 1e-9 * np.eye(X.shape[1]), g)
        beta = beta + step
        if np.max(np.abs(step)) < tol:
            break
    return beta


def pred_logistic(beta, X):
    eta = np.clip(np.asarray(X, dtype=float) @ beta, -25, 25)
    return 1.0 / (1.0 + np.exp(-eta))


def cluster_boot_mean_diff(diff, gid, B=B, seed=SEED):
    df = pd.DataFrame({'d': np.asarray(diff, dtype=float), 'gid': np.asarray(gid)})
    g = df.groupby('gid', sort=False)['d'].agg(['sum', 'count'])
    sums = g['sum'].to_numpy()
    cnts = g['count'].to_numpy()
    G = len(cnts)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)
    est = float(sums.sum() / cnts.sum())
    sd = float(np.std(boot, ddof=1))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_norm = float(2 * _stats.norm.sf(abs(est) / sd)) if sd > 0 else 1.0
    return dict(effect=est, ci=[float(lo), float(hi)], boot_sd=sd, p_norm=p_norm,
                n_games=int(G))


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


def build_panel(con):
    """Add same-game modal main-line ratio ypr_pg to every contract row."""
    m = con[con['modal'] == True]  # noqa: E712
    main = (m.drop_duplicates(['gid', 'pid', 'market'])[['gid', 'pid', 'market', 'line']]
            .pivot_table(index=['gid', 'pid'], columns='market', values='line', aggfunc='first')
            .reset_index())
    main['main_yds'] = main.get('player_reception_yds')
    main['main_rec'] = main.get('player_receptions')
    main['ypr_pg'] = main['main_yds'] / main['main_rec'].replace(0, np.nan)
    con = con.merge(main[['gid', 'pid', 'main_yds', 'main_rec', 'ypr_pg']],
                    on=['gid', 'pid'], how='left')
    # defensive: ensure main line equals row line for modal receptions rows
    chk = con[(con['market'] == 'player_receptions') & (con['modal'] == True)]  # noqa: E712
    n_mismatch = int((chk['line'] != chk['main_rec']).sum())
    assert n_mismatch == 0, f'modal reception line mismatch {n_mismatch}'
    return con, main


def eval_market(con, market, name, mainline_only=False):
    d = con[(con['market'] == market)].copy()
    d = d[d['y'].notna() & d['market_p'].notna() & d['line'].notna() & d['ypr_pg'].notna()]
    if mainline_only:
        d = d[d['modal'] == True]  # noqa: E712
    d['y'] = d['y'].astype(float)
    d['m'] = logit(d['market_p'].to_numpy())
    d['ypr1'] = (d['ypr_pg'].astype(float) - YPR_CENTER) / YPR_SCALE
    for c in POS_COLS:
        d[c] = d[c].astype(float).fillna(0.0)
    d['line_f'] = d['line'].astype(float)
    d['season'] = d['season'].astype(int)
    base_cols = ['m'] + POS_COLS + ['line_f']
    fol_rows = []
    preds = []
    for test_season, train_seasons in FOLDS:
        tr = d[d['season'].isin([int(s) for s in train_seasons])]
        te = d[d['season'] == int(test_season)].copy()
        assert set(tr['gid']).isdisjoint(set(te['gid'])), 'gid overlap across folds'
        assert len(tr) > 0 and len(te) > 0
        Xb_tr = np.column_stack([np.ones(len(tr))] + [tr[c].to_numpy() for c in base_cols])
        Xc_tr = np.column_stack([np.ones(len(tr))] + [tr[c].to_numpy() for c in base_cols]
                                + [tr['ypr1'].to_numpy()])
        Xb_te = np.column_stack([np.ones(len(te))] + [te[c].to_numpy() for c in base_cols])
        Xc_te = np.column_stack([np.ones(len(te))] + [te[c].to_numpy() for c in base_cols]
                                + [te['ypr1'].to_numpy()])
        ytr = tr['y'].to_numpy()
        yte = te['y'].to_numpy()
        bb = fit_logistic(Xb_tr, ytr)
        bc = fit_logistic(Xc_tr, ytr)
        pb = pred_logistic(bb, Xb_te)
        pc = pred_logistic(bc, Xc_te)
        diff = (pc - yte) ** 2 - (pb - yte) ** 2
        est = cluster_boot_mean_diff(diff, te['gid'].to_numpy())
        fol_rows.append(dict(
            test_season=int(test_season), train_seasons=[int(s) for s in train_seasons],
            n_rows=int(len(te)), n_games=int(te['gid'].nunique()),
            y_mean=float(yte.mean()), market_p_mean=float(te['market_p'].mean()),
            brier_raw_market=float(np.mean((te['market_p'].to_numpy() - yte) ** 2)),
            brier_baseline=float(np.mean((pb - yte) ** 2)),
            brier_challenger=float(np.mean((pc - yte) ** 2)),
            delta_brier=est['effect'], delta_brier_ci=est['ci'],
            coef_ypr1=float(bc[-1]),
            base_coefs=dict(zip(['intercept'] + base_cols, [float(x) for x in bb])),
        ))
        preds.append(pd.DataFrame({
            'gid': te['gid'].to_numpy(), 'season': int(test_season),
            'y': yte, 'market_p': te['market_p'].to_numpy(),
            'p_base': pb, 'p_chal': pc, 'diff_brier': diff,
            'ypr_pg': te['ypr_pg'].to_numpy(),
            'is_wr': te['is_wr'].to_numpy(), 'is_te': te['is_te'].to_numpy(),
            'is_rb': te['is_rb'].to_numpy(), 'line': te['line_f'].to_numpy(),
        }))
    P = pd.concat(preds, ignore_index=True)
    pooled = cluster_boot_mean_diff(P['diff_brier'].to_numpy(), P['gid'].to_numpy())
    # descriptive by position
    by_pos = {}
    for pos, mask in [
        ('WR', P['is_wr'].to_numpy() == 1),
        ('TE', P['is_te'].to_numpy() == 1),
        ('RB', P['is_rb'].to_numpy() == 1),
        ('other', (P['is_wr'].to_numpy() + P['is_te'].to_numpy() + P['is_rb'].to_numpy()) == 0),
    ]:
        sub = P[mask]
        if len(sub) < 50:
            continue
        e = cluster_boot_mean_diff(sub['diff_brier'].to_numpy(), sub['gid'].to_numpy())
        by_pos[pos] = dict(n_rows=int(len(sub)), n_games=e['n_games'],
                           delta_brier=e['effect'], ci=e['ci'], p_norm=e['p_norm'],
                           hit=float(sub['y'].mean()), market_p_mean=float(sub['market_p'].mean()))
    # descriptive fixed ypr terciles (cut values from preflight: 8.6 / 11.4)
    by_tc = {}
    for lab, mask in [
        ('low_le_8.6', P['ypr_pg'].to_numpy() <= 8.6),
        ('mid', (P['ypr_pg'].to_numpy() > 8.6) & (P['ypr_pg'].to_numpy() < 11.4)),
        ('high_ge_11.4', P['ypr_pg'].to_numpy() >= 11.4),
    ]:
        sub = P[mask]
        if len(sub) < 50:
            continue
        e = cluster_boot_mean_diff(sub['diff_brier'].to_numpy(), sub['gid'].to_numpy())
        hm = float(np.mean(sub['y'] - sub['market_p']))
        by_tc[lab] = dict(n_rows=int(len(sub)), n_games=int(sub['gid'].nunique()),
                          hit=float(sub['y'].mean()),
                          market_p_mean=float(sub['market_p'].mean()),
                          hit_minus_market_p=hm,
                          brier_base=float(np.mean((sub['p_base'] - sub['y']) ** 2)),
                          brier_chal=float(np.mean((sub['p_chal'] - sub['y']) ** 2)),
                          delta_brier=e['effect'], ci=e['ci'])
    return dict(
        name=name, market=market, mainline_only=mainline_only,
        n_rows_usable=int(len(d)), n_games_usable=int(d['gid'].nunique()),
        n_rows_test=int(len(P)), n_games_test=int(P['gid'].nunique()),
        folds=fol_rows,
        pooled=dict(n_rows=int(len(P)), n_games=int(P['gid'].nunique()),
                    delta_brier=pooled['effect'], delta_brier_ci=pooled['ci'],
                    boot_sd=pooled['boot_sd'], p_norm=pooled['p_norm'],
                    brier_raw_market=float(np.mean((P['market_p'] - P['y']) ** 2)),
                    brier_baseline=float(np.mean((P['p_base'] - P['y']) ** 2)),
                    brier_challenger=float(np.mean((P['p_chal'] - P['y']) ** 2)),
                    coef_ypr1_folds=[r['coef_ypr1'] for r in fol_rows]),
        by_position=by_pos, by_ypr_tercile=by_tc,
    )


def main():
    cap = look_ledger.check_planned_looks({SAMPLE_ID: 3})
    print('look capacity:', json.dumps(cap), flush=True)
    con = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nfl_contracts_features.parquet')
    con, main = build_panel(con)
    print('panel rows', len(con), 'with ypr', int(con['ypr_pg'].notna().sum()),
          'unique player-games with ypr', int(main['ypr_pg'].notna().sum()), flush=True)
    rec = eval_market(con, 'player_receptions', 'receptions_pooled')
    print('receptions pooled done', flush=True)
    recm = eval_market(con, 'player_receptions', 'receptions_mainline', mainline_only=True)
    print('receptions mainline done', flush=True)
    yds = eval_market(con, 'player_reception_yds', 'rec_yds_pooled')
    print('rec yds pooled done', flush=True)
    result = dict(
        round=525, generated_utc=pd.Timestamp.utcnow().isoformat(),
        factor='NFL implied yards per reception: (same-game modal receiving-yards main line / modal receptions main line - 9.50) / 1.0, per +1.0 ypr',
        sample_id=SAMPLE_ID, seed=SEED, bootstrap_draws=B,
        data_meta=dict(
            panel_rows=int(len(con)),
            contracts_with_ypr=int(con['ypr_pg'].notna().sum()),
            receptions_usable_rows=rec['n_rows_usable'],
            receptions_usable_games=rec['n_games_usable'],
            receptions_test_rows=rec['n_rows_test'],
            receptions_test_games=rec['n_games_test'],
            receptions_mainline_test_rows=recm['n_rows_test'],
            receptions_mainline_test_games=recm['n_games_test'],
            rec_yds_usable_rows=yds['n_rows_usable'],
            rec_yds_test_rows=yds['n_rows_test'],
            rec_yds_test_games=yds['n_games_test'],
        ),
        receptions_pooled=rec, receptions_mainline=recm, rec_yds_pooled=yds,
    )
    pvals = [rec['pooled']['p_norm'], recm['pooled']['p_norm'], yds['pooled']['p_norm']]
    adj = holm(pvals)
    looks = [
        (SAMPLE_ID, '525', 'receptions_pooled_dBrier', rec['pooled']['delta_brier'],
         rec['pooled']['delta_brier_ci'], rec['n_rows_test'], rec['pooled']['boot_sd']),
        (SAMPLE_ID, '525', 'receptions_mainline_dBrier', recm['pooled']['delta_brier'],
         recm['pooled']['delta_brier_ci'], recm['n_rows_test'], recm['pooled']['boot_sd']),
        (SAMPLE_ID, '525', 'rec_yds_pooled_dBrier', yds['pooled']['delta_brier'],
         yds['pooled']['delta_brier_ci'], yds['n_rows_test'], yds['pooled']['boot_sd']),
    ]
    look_rows = []
    for (sid, rnd, var, eff, ci, n, sd) in looks:
        if not (ci[0] < eff < ci[1]):
            ci = [eff - 1.96 * sd, eff + 1.96 * sd]
        row = look_ledger.register_look(sid, rnd, var, eff, tuple(ci), n)
        look_rows.append(row)
    result['looks_registered'] = look_rows
    result['multiplicity'] = dict(
        raw_p_norm=dict(receptions_pooled=pvals[0], receptions_mainline=pvals[1],
                        rec_yds_pooled=pvals[2]),
        holm_p=dict(receptions_pooled=float(adj[0]), receptions_mainline=float(adj[1]),
                    rec_yds_pooled=float(adj[2])),
        family_size=3,
    )
    with open(OUT / 'result.json', 'w') as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result['multiplicity'], indent=2))
    for k in ['receptions_pooled', 'receptions_mainline', 'rec_yds_pooled']:
        print(k.upper(), 'POOLED', json.dumps(result[k]['pooled'], indent=2))
        for fr in result[k]['folds']:
            print('  fold', fr['test_season'], 'n', fr['n_rows'], 'games', fr['n_games'],
                  'dBrier', round(fr['delta_brier'], 7), 'coef_ypr1', round(fr['coef_ypr1'], 5))


if __name__ == '__main__':
    main()
