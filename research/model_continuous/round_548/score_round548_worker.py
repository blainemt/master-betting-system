"""Round 548 Agent37 worker: covariate-conditional same-player Gaussian copula
dependence on multi-season NBA/NFL closing-line prop panels (bookmaker-close
no-vig proxy; no real Kalshi ask).

Challenger: Gaussian copula anchored at each market's closing main-line no-vig
probability with correlation rho(z) = tanh(b0 + b1*z), where z is the
training-standardized closing main line of the anchor market (points for NBA
looks, receptions for the NFL look).  Baseline: same copula with constant rho
on the same marginals.  Scored on joint cell Brier and log-loss, chronological
walk-forward folds.

Runs off-box (CoS-108). Reads input parquets from AGENT37_INPUT_DIR, writes
shard_<i>.json to AGENT37_OUTPUT_DIR. Light, no writes outside output dir.
"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import ndtr, ndtri

SEED = 20261248
GL_X, GL_W = np.polynomial.legendre.leggauss(24)
GLT_O, GLT_W = np.polynomial.legendre.leggauss(192)
GLT_I, GLT_IW = np.polynomial.legendre.leggauss(96)

NBA_FOLDS = [(1, '2024-25', ['2023-24']), (2, '2025-26', ['2023-24', '2024-25'])]
NFL_FOLDS = [(1, 2024, [2023]), (2, 2025, [2023, 2024])]


def bvnorm_cdf(h, k, rho, XI=GL_X, WI=GL_W):
    """Phi_2(h, k; rho) via Gauss-Legendre on the Plackett integral.
    h, k, rho broadcastable (rho may be scalar or per-row array)."""
    h = np.asarray(h, dtype=float)
    k = np.asarray(k, dtype=float)
    shape = np.broadcast_shapes(h.shape, k.shape, np.shape(rho))
    hb = np.broadcast_to(h, shape).ravel()
    kb = np.broadcast_to(k, shape).ravel()
    rb = np.broadcast_to(np.asarray(rho, dtype=float), shape).ravel()
    base = ndtr(hb) * ndtr(kb)
    t = 0.5 * rb[:, None] * (XI[None, :] + 1.0)
    w = 0.5 * rb[:, None] * WI[None, :]
    denom = 1.0 - t * t
    expo = -(hb[:, None] ** 2 - 2.0 * hb[:, None] * kb[:, None] * t
             + kb[:, None] ** 2) / (2.0 * denom)
    f = np.exp(expo) / (2.0 * np.pi * np.sqrt(denom))
    out = base + (f * w).sum(axis=1)
    return out.reshape(shape)


def bv_cells(p_a, p_b, rho):
    """4-cell joint probabilities [11, 10, 01, 00], bivariate Gaussian copula."""
    p_a = np.clip(np.asarray(p_a, dtype=float), 1e-9, 1 - 1e-9)
    p_b = np.clip(np.asarray(p_b, dtype=float), 1e-9, 1 - 1e-9)
    t_a = -ndtri(p_a)
    t_b = -ndtri(p_b)
    B = bvnorm_cdf(t_a, t_b, rho)
    p11 = p_a + p_b - 1.0 + B
    p11 = np.clip(p11, np.maximum(0.0, p_a + p_b - 1.0), np.minimum(p_a, p_b))
    p10 = p_a - p11
    p01 = p_b - p11
    p00 = 1.0 - p_a - p_b + p11
    return np.stack([p11, p10, p01, p00], axis=1)


def bv_cell_index(y_a, y_b):
    y_a = np.asarray(y_a, dtype=int)
    y_b = np.asarray(y_b, dtype=int)
    return 2 * (1 - y_a) + (1 - y_b)


def fit_rho_const(p_a, p_b, y_a, y_b):
    idx = bv_cell_index(y_a, y_b)
    ar = np.arange(len(idx))

    def neg_ll(rho):
        cells = bv_cells(p_a, p_b, rho)
        return -float(np.sum(np.log(np.clip(cells[ar, idx], 1e-12, 1.0))))

    opt = minimize_scalar(neg_ll, bounds=(-0.95, 0.95), method='bounded',
                          options={'xatol': 1e-5})
    return dict(rho=float(opt.x), ll=float(-opt.fun), n=int(len(idx)),
                success=bool(opt.success))


def fit_rho_cond(p_a, p_b, y_a, y_b, z, rho0):
    idx = bv_cell_index(y_a, y_b)
    ar = np.arange(len(idx))
    r0 = float(min(0.9499, max(-0.9499, rho0)))

    def neg_ll(b):
        rho = np.tanh(b[0] + b[1] * z)
        cells = bv_cells(p_a, p_b, rho)
        return -float(np.sum(np.log(np.clip(cells[ar, idx], 1e-12, 1.0))))

    starts = [np.array([np.arctanh(r0), 0.0]),
              np.array([np.arctanh(r0), 0.10]),
              np.array([np.arctanh(r0), -0.10])]
    best = None
    for x0 in starts:
        res = minimize(neg_ll, x0=x0, method='L-BFGS-B',
                       bounds=[(-3.0, 3.0), (-3.0, 3.0)],
                       options={'maxiter': 500, 'ftol': 1e-13, 'gtol': 1e-9})
        if best is None or res.fun < best.fun:
            best = res
    return dict(b0=float(best.x[0]), b1=float(best.x[1]), ll=float(-best.fun),
                n=int(len(idx)), success=bool(best.success), nit=int(best.nit))


def tri_cells(p1, p2, p3, r12, r13, r23, XO=GLT_O, WO=GLT_W,
              XI=GLT_I, WI=GLT_IW):
    """8-cell probabilities [000..111] for trivariate Gaussian copula.
    r12, r13, r23 may be scalars or per-row arrays."""
    p1 = np.clip(np.asarray(p1, dtype=float), 1e-9, 1 - 1e-9)
    p2 = np.clip(np.asarray(p2, dtype=float), 1e-9, 1 - 1e-9)
    p3 = np.clip(np.asarray(p3, dtype=float), 1e-9, 1 - 1e-9)
    n = len(p1)
    r12 = np.broadcast_to(np.asarray(r12, dtype=float), (n,)).astype(float)
    r13 = np.broadcast_to(np.asarray(r13, dtype=float), (n,)).astype(float)
    r23 = np.broadcast_to(np.asarray(r23, dtype=float), (n,)).astype(float)
    t1, t2, t3 = -ndtri(p1), -ndtri(p2), -ndtri(p3)
    B12 = bvnorm_cdf(t1, t2, r12, XI, WI)
    B13 = bvnorm_cdf(t1, t3, r13, XI, WI)
    B23 = bvnorm_cdf(t2, t3, r23, XI, WI)
    # trinormal CDF via conditioning on third variable
    s1 = np.sqrt(np.maximum(1.0 - r13 ** 2, 1e-15))
    s2 = np.sqrt(np.maximum(1.0 - r23 ** 2, 1e-15))
    rcond = np.clip((r12 - r13 * r23) / (s1 * s2), -0.999999, 0.999999)
    pc = ndtr(t3)
    u = pc[:, None] * (XO[None, :] + 1.0) / 2.0
    z = ndtri(np.clip(u, 1e-300, 1.0 - 1e-15))
    arg1 = (t1[:, None] - r13[:, None] * z) / s1[:, None]
    arg2 = (t2[:, None] - r23[:, None] * z) / s2[:, None]
    nx = len(XO)
    rc_flat = np.repeat(rcond, nx)
    bv = bvnorm_cdf(arg1.ravel(), arg2.ravel(), rc_flat, XI, WI).reshape(arg1.shape)
    T = (bv * (WO[None, :] / 2.0)).sum(axis=1) * pc
    q12 = p1 + p2 - 1.0 + B12
    q13 = p1 + p3 - 1.0 + B13
    q23 = p2 + p3 - 1.0 + B23
    p111 = p1 + p2 + p3 - 2.0 + (B12 + B13 + B23) - T
    p110 = q12 - p111
    p101 = q13 - p111
    p011 = q23 - p111
    p100 = p1 - p110 - p101 - p111
    p010 = p2 - p110 - p011 - p111
    p001 = p3 - p101 - p011 - p111
    cells = np.stack([np.zeros_like(p1), p001, p010, p011,
                      p100, p101, p110, p111], axis=1)
    cells[:, 0] = 1.0 - cells[:, 1:].sum(axis=1)
    nc = int(np.sum((cells < 0).any(axis=1)))
    cells = np.clip(cells, 0.0, 1.0)
    cells = cells / cells.sum(axis=1, keepdims=True)
    return cells, nc


def shrink_corr(r12, r13, r23):
    """Minimal uniform off-diagonal shrinkage (lambda = 0.995^k) to PD.
    Accepts arrays; returns adjusted arrays, raw min eig, repair k array."""
    r12 = np.asarray(r12, dtype=float)
    r13 = np.asarray(r13, dtype=float)
    r23 = np.asarray(r23, dtype=float)
    shape = np.broadcast_shapes(r12.shape, r13.shape, r23.shape)
    r12 = np.broadcast_to(r12, shape).astype(float).ravel().copy()
    r13 = np.broadcast_to(r13, shape).astype(float).ravel().copy()
    r23 = np.broadcast_to(r23, shape).astype(float).ravel().copy()
    n = len(r12)
    R = np.zeros((n, 3, 3))
    R[:, 0, 0] = R[:, 1, 1] = R[:, 2, 2] = 1.0
    R[:, 0, 1] = R[:, 1, 0] = r12
    R[:, 0, 2] = R[:, 2, 0] = r13
    R[:, 1, 2] = R[:, 2, 1] = r23
    ev = np.linalg.eigvalsh(R)
    raw_min_eig = ev.min(axis=1)
    k_arr = np.zeros(n, dtype=int)
    bad = np.where(raw_min_eig <= 1e-8)[0]
    had_repair_flag = bad.size > 0
    for i in bad:
        for k in range(1, 400):
            lam = 0.995 ** k
            rr = np.array([[1.0, lam * r12[i], lam * r13[i]],
                           [lam * r12[i], 1.0, lam * r23[i]],
                           [lam * r13[i], lam * r23[i], 1.0]])
            if np.linalg.eigvalsh(rr).min() > 1e-8:
                r12[i] = lam * r12[i]
                r13[i] = lam * r13[i]
                r23[i] = lam * r23[i]
                k_arr[i] = k
                break
    return (r12.reshape(shape) if shape else r12[0],
            r13.reshape(shape) if shape else r13[0],
            r23.reshape(shape) if shape else r23[0],
            raw_min_eig.reshape(shape) if shape else raw_min_eig[0],
            k_arr.reshape(shape) if shape else k_arr[0],
            had_repair_flag)


def tri_cell_index(y1, y2, y3):
    return 4 * np.asarray(y1, dtype=int) + 2 * np.asarray(y2, dtype=int) + np.asarray(y3, dtype=int)


def score_cells(cells, idx):
    onehot = np.eye(cells.shape[1])[idx]
    brier = ((cells - onehot) ** 2).sum(axis=1)
    ll = -np.log(np.clip(cells[np.arange(len(idx)), idx], 1e-6, 1 - 1e-6))
    return brier, ll


def build_nba(parq):
    d = pd.read_parquet(parq, columns=['gid', 'pid', 'season', 'market', 'line',
                                       'nv_over', 'actual', 'over'])
    d = d.dropna(subset=['line', 'nv_over', 'actual'])
    d = d[(d['nv_over'] > 0) & (d['nv_over'] < 1)].copy()
    assert d.duplicated(['gid', 'pid', 'market']).sum() == 0
    d['gid'] = d['gid'].astype(str)
    d['pid'] = d['pid'].astype(str)
    assert ((d['actual'] > d['line']).astype(int) == d['over'].astype(int)).all()
    assert int((d['actual'] == d['line']).sum()) == 0

    def combine(mkts):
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

    pair = combine(['player_points', 'player_threes'])
    triple = combine(['player_points', 'player_rebounds', 'player_assists'])
    return pair, triple


def build_nfl(parq):
    d = pd.read_parquet(parq, columns=['gid', 'pid', 'season', 'market', 'line',
                                       'modal', 'market_p', 'actual', 'y'])
    d = d[d['modal'] == True].copy()
    d = d.dropna(subset=['line', 'market_p', 'actual'])
    d = d[(d['market_p'] > 0) & (d['market_p'] < 1)].copy()
    assert d.duplicated(['gid', 'pid', 'market']).sum() == 0
    d['gid'] = d['gid'].astype(str)
    d['pid'] = d['pid'].astype(str)
    d['season'] = d['season'].astype(int)
    assert ((d['actual'] > d['line']).astype(int) == d['y'].astype(int)).all()
    assert int((d['actual'] == d['line']).sum()) == 0
    parts = []
    for k, m in enumerate(['player_receptions', 'player_reception_yds'], start=1):
        s = d[d['market'] == m][['gid', 'pid', 'season', 'line', 'market_p',
                                 'actual']].copy()
        s.columns = ['gid', 'pid', 'season', f'line{k}', f'p{k}', f'actual{k}']
        parts.append(s)
    t = parts[0].merge(parts[1], on=['gid', 'pid', 'season'], how='inner')
    for k in (1, 2):
        t[f'y{k}'] = (t[f'actual{k}'] > t[f'line{k}']).astype(int)
    return t.sort_values(['season', 'gid', 'pid']).reset_index(drop=True)


def run_pair(look, df, folds, shard, nshard, selftest):
    fits = {}
    frames = []
    for fold_id, test_season, train_seasons in folds:
        train = df[df['season'].isin(train_seasons)]
        test = df[df['season'] == test_season].sort_values(['gid', 'pid']).reset_index(drop=True)
        assert len(set(train['gid']) & set(test['gid'])) == 0
        x_tr = train['line1'].to_numpy(float)
        x_te = test['line1'].to_numpy(float)
        m, sd = float(x_tr.mean()), float(x_tr.std(ddof=1))
        z_tr = (x_tr - m) / sd
        z_te = (x_te - m) / sd
        fitc = fit_rho_const(train['p1'].to_numpy(), train['p2'].to_numpy(),
                             train['y1'].to_numpy(), train['y2'].to_numpy())
        fitcd = fit_rho_cond(train['p1'].to_numpy(), train['p2'].to_numpy(),
                             train['y1'].to_numpy(), train['y2'].to_numpy(),
                             z_tr, fitc['rho'])
        fits[fold_id] = dict(fold=fold_id, test_season=str(test_season),
                             train_seasons=[str(s) for s in train_seasons],
                             train_n=int(len(train)), test_n=int(len(test)),
                             cov_mean=m, cov_sd=sd,
                             rho_const=fitc['rho'], const_ll=fitc['ll'],
                             beta0=fitcd['b0'], beta1=fitcd['b1'],
                             cond_ll=fitcd['ll'], cond_success=fitcd['success'])
        test = test.copy()
        test['fold'] = fold_id
        test['z'] = z_te
        frames.append(test)
    test_all = pd.concat(frames, ignore_index=True)
    n_total = len(test_all)
    pos = np.arange(n_total)
    if selftest:
        sel = pos < 1  # one row per look
    else:
        sel = pos % nshard == shard
    chunk = test_all.loc[sel]
    if len(chunk) == 0:
        return [], fits, dict(n_total=int(n_total), n_rows=0, clip_cells=0,
                              max_sum_err=0.0, max_marg_err=0.0, repairs=0)
    rows = []
    clip_cells = 0
    max_sum_err = 0.0
    max_marg_err = 0.0
    repairs = 0
    for fold_id, g in chunk.groupby('fold', sort=True):
        f = fits[fold_id]
        p1 = g['p1'].to_numpy(float)
        p2 = g['p2'].to_numpy(float)
        y1 = g['y1'].to_numpy(int)
        y2 = g['y2'].to_numpy(int)
        z = g['z'].to_numpy(float)
        rho_cd = np.tanh(f['beta0'] + f['beta1'] * z)
        rho_ct = f['rho_const']
        c_cd = bv_cells(p1, p2, rho_cd)
        c_ct = bv_cells(p1, p2, rho_ct)
        raw_sum = np.abs(c_cd.sum(axis=1) - 1.0)
        max_sum_err = max(max_sum_err, float(raw_sum.max()))
        clip_cells += int(((c_cd < 0) | (c_cd > 1)).sum())
        clip_cells += int(((c_ct < 0) | (c_ct > 1)).sum())
        # marginal recovery
        mer = max(float(np.max(np.abs(c_cd[:, [0, 1]].sum(axis=1) - p1))),
                  float(np.max(np.abs(c_cd[:, [0, 2]].sum(axis=1) - p2))),
                  float(np.max(np.abs(c_ct[:, [0, 1]].sum(axis=1) - p1))),
                  float(np.max(np.abs(c_ct[:, [0, 2]].sum(axis=1) - p2))))
        max_marg_err = max(max_marg_err, mer)
        c_cd = np.clip(c_cd, 0, 1)
        c_cd = c_cd / c_cd.sum(axis=1, keepdims=True)
        c_ct = np.clip(c_ct, 0, 1)
        c_ct = c_ct / c_ct.sum(axis=1, keepdims=True)
        idx = bv_cell_index(y1, y2)
        bc, lc = score_cells(c_cd, idx)
        bt, lt = score_cells(c_ct, idx)
        for r in range(len(g)):
            rows.append(dict(
                fold=int(fold_id), gid=str(g['gid'].iloc[r]), pid=str(g['pid'].iloc[r]),
                z=float(z[r]), p1=float(p1[r]), p2=float(p2[r]),
                y1=int(y1[r]), y2=int(y2[r]),
                brier_cond=float(bc[r]), brier_const=float(bt[r]),
                ll_cond=float(lc[r]), ll_const=float(lt[r]),
                rho_cond=float(rho_cd[r]), rho_const=float(rho_ct),
            ))
    diag = dict(n_total=int(n_total), n_rows=len(rows), clip_cells=int(clip_cells),
                max_sum_err=float(max_sum_err), max_marg_err=float(max_marg_err),
                repairs=int(repairs))
    return rows, fits, diag


def run_triple(look, df, folds, shard, nshard, selftest):
    fits = {}
    frames = []
    pairs = [(1, 2), (1, 3), (2, 3)]
    for fold_id, test_season, train_seasons in folds:
        train = df[df['season'].isin(train_seasons)]
        test = df[df['season'] == test_season].sort_values(['gid', 'pid']).reset_index(drop=True)
        assert len(set(train['gid']) & set(test['gid'])) == 0
        x_tr = train['line1'].to_numpy(float)
        x_te = test['line1'].to_numpy(float)
        m, sd = float(x_tr.mean()), float(x_tr.std(ddof=1))
        z_tr = (x_tr - m) / sd
        z_te = (x_te - m) / sd
        fit = dict(fold=fold_id, test_season=str(test_season),
                   train_seasons=[str(s) for s in train_seasons],
                   train_n=int(len(train)), test_n=int(len(test)),
                   cov_mean=m, cov_sd=sd)
        rhos_c = []
        for (ia, ib) in pairs:
            fc = fit_rho_const(train[f'p{ia}'].to_numpy(), train[f'p{ib}'].to_numpy(),
                               train[f'y{ia}'].to_numpy(), train[f'y{ib}'].to_numpy())
            fd = fit_rho_cond(train[f'p{ia}'].to_numpy(), train[f'p{ib}'].to_numpy(),
                              train[f'y{ia}'].to_numpy(), train[f'y{ib}'].to_numpy(),
                              z_tr, fc['rho'])
            fit[f'rho{ia}{ib}_const'] = fc['rho']
            fit[f'beta0_{ia}{ib}'] = fd['b0']
            fit[f'beta1_{ia}{ib}'] = fd['b1']
            fit[f'cond_success_{ia}{ib}'] = bool(fd['success'])
            rhos_c.append(fc['rho'])
        r12, r13, r23, raw_min, karr, repaired = shrink_corr(rhos_c[0], rhos_c[1], rhos_c[2])
        fit['const_raw_min_eig'] = float(raw_min)
        fit['const_repair_k'] = int(karr)
        fit['const_projected'] = bool(repaired)
        fits[fold_id] = fit
        test = test.copy()
        test['fold'] = fold_id
        test['z'] = z_te
        frames.append(test)
    test_all = pd.concat(frames, ignore_index=True)
    n_total = len(test_all)
    pos = np.arange(n_total)
    if selftest:
        sel = pos < 1
    else:
        sel = pos % nshard == shard
    chunk = test_all.loc[sel]
    if len(chunk) == 0:
        return [], fits, dict(n_total=int(n_total), n_rows=0, clip_cells=0,
                              max_sum_err=0.0, max_marg_err=0.0, repairs=0,
                              max_repair_k=0)
    rows = []
    clip_cells = 0
    max_marg_err = 0.0
    repairs = 0
    max_k = 0
    for fold_id, g in chunk.groupby('fold', sort=True):
        f = fits[fold_id]
        p1 = g['p1'].to_numpy(float)
        p2 = g['p2'].to_numpy(float)
        p3 = g['p3'].to_numpy(float)
        y1 = g['y1'].to_numpy(int)
        y2 = g['y2'].to_numpy(int)
        y3 = g['y3'].to_numpy(int)
        z = g['z'].to_numpy(float)
        r12 = np.tanh(f['beta0_12'] + f['beta1_12'] * z)
        r13 = np.tanh(f['beta0_13'] + f['beta1_13'] * z)
        r23 = np.tanh(f['beta0_23'] + f['beta1_23'] * z)
        r12, r13, r23, raw_min, karr, had_rep = shrink_corr(r12, r13, r23)
        repairs += int(np.sum(karr > 0))
        max_k = max(max_k, int(karr.max()))
        cells_cd = np.empty((len(g), 8))
        cells_ct = np.empty((len(g), 8))
        c12, c13, c23 = f['rho12_const'], f['rho13_const'], f['rho23_const']
        batch = 256
        for start in range(0, len(g), batch):
            end = min(start + batch, len(g))
            cc, nc = tri_cells(p1[start:end], p2[start:end], p3[start:end],
                               r12[start:end], r13[start:end], r23[start:end])
            ct, nct = tri_cells(p1[start:end], p2[start:end], p3[start:end],
                                c12, c13, c23)
            cells_cd[start:end] = cc
            cells_ct[start:end] = ct
            clip_cells += nc + nct
        mer = 0.0
        for cells in (cells_cd, cells_ct):
            m1 = cells[:, 4:].sum(axis=1)
            m2 = cells[:, [2, 3, 6, 7]].sum(axis=1)
            m3 = cells[:, [1, 3, 5, 7]].sum(axis=1)
            mer = max(mer, float(np.max(np.abs(m1 - p1))),
                      float(np.max(np.abs(m2 - p2))),
                      float(np.max(np.abs(m3 - p3))))
        max_marg_err = max(max_marg_err, mer)
        idx = tri_cell_index(y1, y2, y3)
        bc, lc = score_cells(cells_cd, idx)
        bt, lt = score_cells(cells_ct, idx)
        for r in range(len(g)):
            rows.append(dict(
                fold=int(fold_id), gid=str(g['gid'].iloc[r]), pid=str(g['pid'].iloc[r]),
                z=float(z[r]), p1=float(p1[r]), p2=float(p2[r]), p3=float(p3[r]),
                y1=int(y1[r]), y2=int(y2[r]), y3=int(y3[r]),
                brier_cond=float(bc[r]), brier_const=float(bt[r]),
                ll_cond=float(lc[r]), ll_const=float(lt[r]),
                r12=float(r12[r]), r13=float(r13[r]), r23=float(r23[r]),
                raw_min_eig=float(raw_min[r]), repair_k=int(karr[r]),
            ))
    diag = dict(n_total=int(n_total), n_rows=len(rows), clip_cells=int(clip_cells),
                max_sum_err=0.0, max_marg_err=float(max_marg_err),
                repairs=int(repairs), max_repair_k=int(max_k))
    return rows, fits, diag


def find_input(in_dir, name):
    p = in_dir / name
    if p.exists():
        return p
    cand = list(in_dir.rglob(name))
    assert cand, f'{name} not found in {in_dir}'
    return cand[0]


def main():
    t0 = time.time()
    IN = Path(os.environ.get('AGENT37_INPUT_DIR', '.'))
    OUT = Path(os.environ.get('AGENT37_OUTPUT_DIR', './out'))
    OUT.mkdir(parents=True, exist_ok=True)
    shard = int(os.environ.get('AGENT37_SHARD_INDEX', '0'))
    nshard = int(os.environ.get('AGENT37_SHARD_COUNT', '1'))
    selftest = '--selftest' in sys.argv

    nba_pair, nba_triple = build_nba(find_input(IN, 'fs_nba_base.parquet'))
    nfl_pair = build_nfl(find_input(IN, 'fs_nfl_contracts_features.parquet'))

    out_rows = {}
    out_fits = {}
    out_diag = {}
    specs = [
        ('nba_pts_x_3pm_biv', 'pair', nba_pair, NBA_FOLDS),
        ('nba_pra_trivar', 'triple', nba_triple, NBA_FOLDS),
        ('nfl_rec_x_recyds_biv', 'pair', nfl_pair, NFL_FOLDS),
    ]
    for look, kind, table, folds in specs:
        if kind == 'pair':
            rows, fits, diag = run_pair(look, table, folds, shard, nshard, selftest)
        else:
            rows, fits, diag = run_triple(look, table, folds, shard, nshard, selftest)
        out_rows[look] = rows
        out_fits[look] = fits
        out_diag[look] = diag
        print(f'shard {shard} {look}: scored {len(rows)} rows', flush=True)

    out = dict(shard=shard, nshard=nshard, seed=SEED, selftest=bool(selftest),
               rows=out_rows, fits=out_fits, diag=out_diag,
               elapsed_sec=round(time.time() - t0, 2))
    name = 'selftest.json' if selftest else f'shard_{shard:02d}.json'
    (OUT / name).write_text(json.dumps(out))
    print(f'shard {shard}: wrote {name} elapsed={out["elapsed_sec"]}s', flush=True)


if __name__ == '__main__':
    main()
