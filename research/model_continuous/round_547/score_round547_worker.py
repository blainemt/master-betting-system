"""Round 547 Agent37 worker: full-season multi-season walk-forward QUADRIVARIATE
(4-market, 16-cell, same-player) Gaussian copula on NBA closing-line prop quads
(points, rebounds, assists, threes) from fs_nba_base.parquet.

Runs off-box (CoS-108). Reads input parquet from AGENT37_INPUT_DIR, writes
shard_<i>.json to AGENT37_OUTPUT_DIR. No real Kalshi ask is used.
"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize_scalar
from scipy.special import ndtr, ndtri

SEED = 20261247
GL_X, GL_W = np.polynomial.legendre.leggauss(24)

MARKETS = ['player_points', 'player_rebounds', 'player_assists', 'player_threes']
FOLDS = [(1, '2024-25', ['2023-24']), (2, '2025-26', ['2023-24', '2024-25'])]
# pairwise index pairs (0-based markets)
PAIRS = [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)]


def bvnorm_cdf(h, k, rho, XI=GL_X, WI=GL_W):
    """Phi_2(h, k; rho) via Gauss-Legendre on the Plackett integral."""
    h = np.asarray(h, dtype=float)
    k = np.asarray(k, dtype=float)
    base = ndtr(h) * ndtr(k)
    if rho == 0.0:
        return base
    t = 0.5 * rho * (XI + 1.0)
    w = 0.5 * rho * WI
    denom = 1.0 - t ** 2
    exponent = -(h[:, None] ** 2 - 2.0 * h[:, None] * k[:, None] * t[None, :]
                 + k[:, None] ** 2) / (2.0 * denom[None, :])
    f = np.exp(exponent) / (2.0 * np.pi * np.sqrt(denom)[None, :])
    return base + (f * w[None, :]).sum(axis=1)


def bv_cell_index(y_a, y_b):
    y_a = np.asarray(y_a, dtype=int)
    y_b = np.asarray(y_b, dtype=int)
    return np.where(y_a == 1, np.where(y_b == 1, 0, 1), np.where(y_b == 1, 2, 3))


def bv_cells(p_a, p_b, rho):
    p_a = np.clip(np.asarray(p_a, dtype=float), 1e-9, 1 - 1e-9)
    p_b = np.clip(np.asarray(p_b, dtype=float), 1e-9, 1 - 1e-9)
    t_a = -ndtri(p_a)
    t_b = -ndtri(p_b)
    B = bvnorm_cdf(t_a, t_b, rho)
    p11 = np.clip(p_a + p_b - 1.0 + B,
                  np.maximum(0.0, p_a + p_b - 1.0),
                  np.minimum(p_a, p_b))
    p10 = p_a - p11
    p01 = p_b - p11
    p00 = 1.0 - p_a - p_b + p11
    return np.stack([p11, p10, p01, p00], axis=1)


def fit_rho(p_a, p_b, y_a, y_b):
    """Training-only bivariate MLE of Gaussian copula correlation rho."""
    idx = bv_cell_index(y_a, y_b)
    ar = np.arange(len(idx))

    def neg_ll(rho):
        cells = bv_cells(p_a, p_b, rho)
        prob = cells[ar, idx]
        return -float(np.sum(np.log(np.clip(prob, 1e-12, 1.0))))

    opt = minimize_scalar(neg_ll, bounds=(-0.95, 0.95), method='bounded',
                          options={'xatol': 1e-5})
    return float(opt.x), float(-opt.fun), int(len(idx))


def project_corr(R):
    R = np.asarray(R, dtype=float).copy()
    np.fill_diagonal(R, 1.0)
    evals, evecs = np.linalg.eigh(R)
    min_eig = float(evals.min())
    if min_eig > 1e-8:
        return R, min_eig, False
    evals = np.clip(evals, 1e-4, None)
    R2 = (evecs * evals) @ evecs.T
    d = np.sqrt(np.diag(R2))
    R2 = R2 / np.outer(d, d)
    np.fill_diagonal(R2, 1.0)
    return R2, min_eig, True


def build_quads(parquet_path):
    df = pd.read_parquet(parquet_path,
                         columns=['gid', 'pid', 'season', 'market', 'line',
                                  'nv_over', 'actual', 'over'])
    df = df.dropna(subset=['line', 'nv_over', 'actual'])
    df = df[(df['nv_over'] > 0) & (df['nv_over'] < 1)].copy()
    assert df.duplicated(['gid', 'pid', 'market']).sum() == 0
    df['gid'] = df['gid'].astype(str)
    df['pid'] = df['pid'].astype(str)
    assert ((df['actual'] > df['line']).astype(int) == df['over'].astype(int)).all()
    assert int((df['actual'] == df['line']).sum()) == 0
    parts = []
    for k, m in enumerate(MARKETS, start=1):
        sub = df[df['market'] == m][['gid', 'pid', 'season', 'line', 'nv_over', 'actual']].copy()
        sub.columns = ['gid', 'pid', 'season', f'line{k}', f'p{k}', f'actual{k}']
        parts.append(sub)
    t = parts[0]
    for s in parts[1:]:
        t = t.merge(s, on=['gid', 'pid', 'season'], how='inner')
    for k in range(1, 5):
        t[f'y{k}'] = (t[f'actual{k}'] > t[f'line{k}']).astype(int)
    t['idx'] = (8 * t['y1'] + 4 * t['y2'] + 2 * t['y3'] + t['y4']).astype(int)
    t = t.sort_values(['season', 'gid', 'pid']).reset_index(drop=True)
    return t


def fit_R(train):
    p = train[['p1', 'p2', 'p3', 'p4']].to_numpy(float)
    y = train[['y1', 'y2', 'y3', 'y4']].to_numpy(int)
    R = np.eye(4)
    rhos = {}
    for (i, j) in PAIRS:
        rho, ll, n = fit_rho(p[:, i], p[:, j], y[:, i], y[:, j])
        R[i, j] = R[j, i] = rho
        rhos[f'rho{i+1}{j+1}'] = rho
    R, min_eig, projected = project_corr(R)
    return R, rhos, min_eig, projected


def cells_quad(p, R, rng_seed=SEED, abseps=1e-5, maxpts=4000):
    """16-cell probabilities for quadrivariate Gaussian copula anchored at p (n,4)."""
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    t = -ndtri(p)
    n = p.shape[0]
    out = np.empty((n, 16))
    for s in range(16):
        bits = np.array([(s >> (3 - k)) & 1 for k in range(4)], dtype=bool)
        sign = np.where(bits, -1.0, 1.0)
        h = np.where(bits[None, :], -t, t)
        Rs = R * np.outer(sign, sign)
        out[:, s] = stats.multivariate_normal.cdf(
            h, mean=np.zeros(4), cov=Rs, abseps=abseps, releps=0.0,
            maxpts=maxpts, rng=np.random.default_rng(rng_seed))
    return out


def indep_quad(p):
    p = np.asarray(p, dtype=float)
    n = p.shape[0]
    out = np.empty((n, 16))
    u = 1.0 - p
    for s in range(16):
        bits = np.array([(s >> (3 - k)) & 1 for k in range(4)], dtype=bool)
        vals = np.where(bits[None, :], p, u)
        out[:, s] = np.prod(vals, axis=1)
    return out


def main():
    t0 = time.time()
    IN = Path(os.environ.get('AGENT37_INPUT_DIR', '.'))
    OUT = Path(os.environ.get('AGENT37_OUTPUT_DIR', './out'))
    OUT.mkdir(parents=True, exist_ok=True)
    shard = int(os.environ.get('AGENT37_SHARD_INDEX', '0'))
    nshard = int(os.environ.get('AGENT37_SHARD_COUNT', '1'))
    selftest = '--selftest' in sys.argv

    parq = IN / 'fs_nba_base.parquet'
    if not parq.exists():
        cand = list(IN.rglob('fs_nba_base.parquet'))
        assert cand, f'input parquet not found in {IN}'
        parq = cand[0]
    quads = build_quads(parq)

    # fold setup and R fitting (deterministic; identical on every shard)
    rho_rows = []
    fold_R = {}
    test_frames = []
    for fold_id, test_season, train_seasons in FOLDS:
        train = quads[quads['season'].isin(train_seasons)]
        test = quads[quads['season'] == test_season].sort_values(['gid', 'pid']).reset_index(drop=True)
        R, rhos, min_eig, projected = fit_R(train)
        fold_R[fold_id] = R
        row = dict(fold=fold_id, test_season=test_season, train_seasons=list(train_seasons),
                   n_train=int(len(train)), min_eig=float(min_eig), projected=bool(projected))
        row.update({k: float(v) for k, v in rhos.items()})
        rho_rows.append(row)
        test = test.copy()
        test['fold'] = fold_id
        test_frames.append(test)
    test_all = pd.concat(test_frames, ignore_index=True)
    n_total = len(test_all)
    pos = np.arange(n_total)
    mine = pos % nshard == shard

    if selftest:
        mine = pos < 3  # tiny logic check only

    rows = []
    max_sum_err = 0.0
    max_marg_err = 0.0
    clip_cells = 0
    raw_min = 1.0
    raw_max = 0.0
    for fold_id, _, _ in FOLDS:
        sub = test_all[test_all['fold'] == fold_id]
        sub_idx = sub.index.to_numpy()
        # global position in test_all (index equals position since reset_index)
        sel = mine[sub_idx]
        if not np.any(sel):
            continue
        chunk = sub.loc[sel]
        p = chunk[['p1', 'p2', 'p3', 'p4']].to_numpy(float)
        y = chunk[['y1', 'y2', 'y3', 'y4']].to_numpy(int)
        idx = chunk['idx'].to_numpy(int)
        R = fold_R[fold_id]
        raw = cells_quad(p, R, rng_seed=SEED + 100 * fold_id)
        raw_min = min(raw_min, float(raw.min()))
        raw_max = max(raw_max, float(raw.max()))
        clip_cells += int(((raw < 0) | (raw > 1)).sum())
        sum_err = float(np.max(np.abs(raw.sum(axis=1) - 1.0)))
        max_sum_err = max(max_sum_err, sum_err)
        # marginal recovery before clip/normalize
        m1 = raw[:, [8, 9, 10, 11, 12, 13, 14, 15]].sum(axis=1)
        m2 = raw[:, [4, 5, 6, 7, 12, 13, 14, 15]].sum(axis=1)
        m3 = raw[:, [2, 3, 6, 7, 10, 11, 14, 15]].sum(axis=1)
        m4 = raw[:, [1, 3, 5, 7, 9, 11, 13, 15]].sum(axis=1)
        merr = float(max(np.max(np.abs(m1 - p[:, 0])), np.max(np.abs(m2 - p[:, 1])),
                         np.max(np.abs(m3 - p[:, 2])), np.max(np.abs(m4 - p[:, 3]))))
        max_marg_err = max(max_marg_err, merr)
        cells = np.clip(raw, 0.0, 1.0)
        cells = cells / cells.sum(axis=1, keepdims=True)
        ind = indep_quad(p)
        onehot = np.eye(16)[idx]
        brier_c = ((cells - onehot) ** 2).sum(axis=1)
        brier_i = ((ind - onehot) ** 2).sum(axis=1)
        ar = np.arange(len(idx))
        ll_c = -np.log(np.clip(cells[ar, idx], 1e-6, 1 - 1e-6))
        ll_i = -np.log(np.clip(ind[ar, idx], 1e-6, 1 - 1e-6))
        idx_all4 = int(15)
        ge3_cells = [7, 11, 13, 14, 15]
        p15_c = cells[:, idx_all4]
        p15_i = ind[:, idx_all4]
        pge3_c = cells[:, ge3_cells].sum(axis=1)
        pge3_i = ind[:, ge3_cells].sum(axis=1)
        y15 = (idx == 15).astype(float)
        yge3 = np.isin(idx, ge3_cells).astype(float)
        for r in range(len(chunk)):
            rows.append(dict(
                fold=int(fold_id), gid=str(chunk['gid'].iloc[r]), pid=str(chunk['pid'].iloc[r]),
                idx=int(idx[r]),
                brier_cop=float(brier_c[r]), brier_ind=float(brier_i[r]),
                ll_cop=float(ll_c[r]), ll_ind=float(ll_i[r]),
                p1111_cop=float(p15_c[r]), p1111_ind=float(p15_i[r]),
                pge3_cop=float(pge3_c[r]), pge3_ind=float(pge3_i[r]),
                y1111=float(y15[r]), yge3=float(yge3[r]),
                p1=float(p[r, 0]), p2=float(p[r, 1]), p3=float(p[r, 2]), p4=float(p[r, 3]),
            ))
        print(f'shard {shard} fold {fold_id}: scored {len(chunk)} rows', flush=True)

    out = dict(
        shard=shard, nshard=nshard, seed=SEED, selftest=bool(selftest),
        n_test_total=int(n_total),
        rho_fits=rho_rows,
        fold_R={str(k): v.tolist() for k, v in fold_R.items()},
        rows=rows,
        counts=dict(n_rows_shard=len(rows), max_abs_sum_err=float(max_sum_err),
                    max_marg_err=float(max_marg_err), clip_cells=int(clip_cells),
                    raw_min=float(raw_min), raw_max=float(raw_max)),
        elapsed_sec=round(time.time() - t0, 2),
    )
    name = 'selftest.json' if selftest else f'shard_{shard:02d}.json'
    (OUT / name).write_text(json.dumps(out))
    print(f'shard {shard}: wrote {name} rows={len(rows)} elapsed={out["elapsed_sec"]}s', flush=True)


if __name__ == '__main__':
    main()
