import json, math, os, sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri
from numpy.polynomial.legendre import leggauss
from numpy.polynomial.hermite import hermgauss

ROOT = Path('/workspace/master-betting/research/freebuff_runs')
WORK = ROOT / 'gh030_work'
HIST = WORK / 'sets_hist.parquet'
F3 = WORK / 'sets_f3.parquet'
RHO = WORK / 'rho_fit.csv'
SEED = 20261227

SCENARIOS = {
    'fee_only': ('fee', 0.0),
    'rfq_064_allin': ('divide', 0.64),
    'rfq_064_fee_sep': ('divide_plus_fee', 0.64),
    'rfq_022_allin': ('divide', 0.22),
    'rfq_095_allin': ('divide', 0.9465),
}
ARCHS = ['singles3', 'parlay', '3x4_equal']
TRAIN_SEASONS = {'2023-24', '2024-25'}
OOS_SEASON = '2025-26'
F3_SEASON = '2026-27-F3'
MIN_CELL_TRAIN = 50
MIN_CELL_EVAL = 50
GLX, GLW = leggauss(16)
GLX = (GLX + 1.0) / 2.0
GLW = GLW / 2.0
GHX, GHW = hermgauss(32)
GHZ = np.sqrt(2.0) * GHX
GHW = GHW / np.sqrt(np.pi)
GL2X, GL2W = leggauss(10)
GL2X = (GL2X + 1.0) / 2.0
GL2W = GL2W / 2.0

def fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def combo_cost_mat(raw, mode, h):
    raw = np.asarray(raw, dtype=float)
    if mode == 'fee':
        return raw + fee(raw)
    d = raw / h
    if mode == 'divide':
        return d
    if mode == 'divide_plus_fee':
        return d + fee(raw)
    raise ValueError(mode)

def pair_prob(p1, p2, rho):
    p1 = np.asarray(p1, dtype=float); p2 = np.asarray(p2, dtype=float)
    if abs(rho) < 1e-12:
        return p1 * p2
    b = math.sqrt(max(1.0 - rho * rho, 1e-12))
    q2 = ndtri(np.clip(p2, 1e-6, 1.0 - 1e-6))
    u = p1[:, None] * GLX[None, :]
    z1 = ndtri(np.clip(u, 1e-9, 1.0 - 1e-9))
    qc = (q2[:, None] - rho * z1) / b
    return p1 * np.sum(ndtr(qc) * GLW[None, :], axis=1)

def triple_prob(p1, p2, p3, rho):
    p1 = np.asarray(p1, dtype=float); p2 = np.asarray(p2, dtype=float); p3 = np.asarray(p3, dtype=float)
    n = len(p1)
    if abs(rho) < 1e-12:
        return p1 * p2 * p3
    q1 = ndtri(np.clip(p1, 1e-6, 1.0 - 1e-6))
    q2 = ndtri(np.clip(p2, 1e-6, 1.0 - 1e-6))
    q3 = ndtri(np.clip(p3, 1e-6, 1.0 - 1e-6))
    out = np.empty(n, dtype=float)
    if rho > 0.0:
        s = math.sqrt(rho); sd = math.sqrt(max(1.0 - rho, 1e-12))
        for lo in range(0, n, 20000):
            hi = min(lo + 20000, n)
            z = GHZ[None, :]
            a1 = ndtr((q1[lo:hi, None] - s * z) / sd)
            a2 = ndtr((q2[lo:hi, None] - s * z) / sd)
            a3 = ndtr((q3[lo:hi, None] - s * z) / sd)
            out[lo:hi] = np.sum(a1 * a2 * a3 * GHW[None, :], axis=1)
        return out
    if rho <= -0.5 + 1e-9:
        raise ValueError(f'rho {rho} outside PSD 3-equicorrelation range')
    om = 1.0 - rho * rho
    cmean = rho / (1.0 + rho)
    csd = math.sqrt(max(1.0 - 2.0 * rho * rho / (1.0 + rho), 1e-12))
    for lo in range(0, n, 4000):
        hi = min(lo + 4000, n)
        p1c = p1[lo:hi]; p2c = p2[lo:hi]
        u1 = p1c[:, None] * GL2X[None, :]
        u2 = p2c[:, None] * GL2X[None, :]
        z1 = ndtri(np.clip(u1, 1e-9, 1.0 - 1e-9))[:, :, None]
        z2 = ndtri(np.clip(u2, 1e-9, 1.0 - 1e-9))[:, None, :]
        logr = -0.5 * math.log(om) - (rho * rho * (z1 * z1 + z2 * z2) - 2.0 * rho * z1 * z2) / (2.0 * om)
        ratio = np.exp(np.clip(logr, -50.0, 50.0))
        mean = cmean * (z1 + z2)
        cp = ndtr((q3[lo:hi, None, None] - mean) / csd)
        w2 = GL2W[None, :, None] * GL2W[None, None, :]
        out[lo:hi] = p1c * p2c * np.sum(ratio * cp * w2, axis=(1, 2))
    return out

def model_probs_df(df, rho_lookup):
    p = df[['p1', 'p2', 'p3']].to_numpy(dtype=float)
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    theta = df['theta'].to_numpy(dtype=float)
    n = len(df)
    out = np.zeros((n, 4), dtype=float)  # P12,P13,P23,P123
    for th in np.unique(theta):
        idx = np.where(theta == th)[0]
        p1 = p[idx, 0]; p2 = p[idx, 1]; p3 = p[idx, 2]
        out[idx, 0] = pair_prob(p1, p2, th)
        out[idx, 1] = pair_prob(p1, p3, th)
        out[idx, 2] = pair_prob(p2, p3, th)
        out[idx, 3] = triple_prob(p1, p2, p3, th)
    return out

def expected_payouts(df, costs, pairmat):
    p = np.clip(df[['p1', 'p2', 'p3']].to_numpy(dtype=float), 1e-6, 1.0 - 1e-6)
    P12, P13, P23, P123 = pairmat[:, 0], pairmat[:, 1], pairmat[:, 2], pairmat[:, 3]
    cs = costs['singles']  # n x 3
    cp = costs['pair12'], costs['pair13'], costs['pair23']
    ct = costs['treble']
    ev_s = np.mean(p / cs, axis=1)
    ev_p = P123 / ct
    ev_3 = 0.25 * (P12 / cp[0] + P13 / cp[1] + P23 / cp[2] + P123 / ct)
    e2_p = P123 / (ct * ct)
    e2_s = (1.0 / 9.0) * (np.sum(p / (cs * cs), axis=1) + 2.0 * (P12 / (cs[:, 0] * cs[:, 1]) + P13 / (cs[:, 0] * cs[:, 2]) + P23 / (cs[:, 1] * cs[:, 2])))
    cross = (1.0 / cp[0]) * (1.0 / cp[1]) + (1.0 / cp[0]) * (1.0 / cp[2]) + (1.0 / cp[1]) * (1.0 / cp[2])
    cross += (1.0 / cp[0] + 1.0 / cp[1] + 1.0 / cp[2]) / ct
    e2_3 = (1.0 / 16.0) * (P12 / (cp[0] ** 2) + P13 / (cp[1] ** 2) + P23 / (cp[2] ** 2) + P123 / (ct ** 2) + 2.0 * P123 * cross)
    return ev_s, ev_p, ev_3, e2_s, e2_p, e2_3

def actual_payouts(df, costs):
    y = df[['y1', 'y2', 'y3']].to_numpy(dtype=float)
    cs = costs['singles']
    cp = costs['pair12'], costs['pair13'], costs['pair23']
    ct = costs['treble']
    pay_s = np.mean(y / cs, axis=1)
    pay_p = (y[:, 0] * y[:, 1] * y[:, 2]) / ct
    pay_3 = 0.25 * (y[:, 0] * y[:, 1] / cp[0] + y[:, 0] * y[:, 2] / cp[1] + y[:, 1] * y[:, 2] / cp[2] + y[:, 0] * y[:, 1] * y[:, 2] / ct)
    return pay_s, pay_p, pay_3

def prep():
    h = pd.read_parquet(HIST)
    f = pd.read_parquet(F3)
    h['era'] = np.where(h['season'].isin(TRAIN_SEASONS), 'train', np.where(h['season'] == OOS_SEASON, 'oos_hist', 'other'))
    f['era'] = 'f3'
    df = pd.concat([h, f], ignore_index=True)
    rho = pd.read_csv(RHO)
    rho = rho[['family', 'sport', 'corr_regime', 'price_band', 'rho']].copy()
    df = df.merge(rho, on=['family', 'sport', 'corr_regime', 'price_band'], how='left')
    df['theta'] = np.where(df['corr_regime'] == 'indep', 0.0, df['rho'].fillna(0.0).astype(float))
    df['cell'] = df['family'] + '|' + df['sport'] + '|' + df['corr_regime'] + '|' + df['price_band']
    a = df[['a1', 'a2', 'a3']].to_numpy(dtype=float)
    p = df[['p1', 'p2', 'p3']].to_numpy(dtype=float)
    costs_all = {}
    singles = a + fee(a)
    for sc, (mode, hval) in SCENARIOS.items():
        d = {}
        d['singles'] = singles
        raw12 = a[:, 0] * a[:, 1]; raw13 = a[:, 0] * a[:, 2]; raw23 = a[:, 1] * a[:, 2]
        raw123 = a[:, 0] * a[:, 1] * a[:, 2]
        d['pair12'] = combo_cost_mat(raw12, mode, hval)
        d['pair13'] = combo_cost_mat(raw13, mode, hval)
        d['pair23'] = combo_cost_mat(raw23, mode, hval)
        d['treble'] = combo_cost_mat(raw123, mode, hval)
        costs_all[sc] = d
    return df, costs_all

def add_model(df, costs_all):
    pm = model_probs_df(df, None)
    df['P12'] = pm[:, 0]; df['P13'] = pm[:, 1]; df['P23'] = pm[:, 2]; df['P123'] = pm[:, 3]
    for sc in SCENARIOS:
        c = costs_all[sc]
        es, ep, e3, e2s, e2p, e23 = expected_payouts(df, c, pm)
        df[f'ev_s_{sc}'] = es; df[f'ev_p_{sc}'] = ep; df[f'ev_3_{sc}'] = e3
        df[f'e2_s_{sc}'] = e2s; df[f'e2_p_{sc}'] = e2p; df[f'e2_3_{sc}'] = e23
        ps, pp, p3 = actual_payouts(df, c)
        df[f'pay_s_{sc}'] = ps; df[f'pay_p_{sc}'] = pp; df[f'pay_3_{sc}'] = p3
    return df

PREFIX = {'singles3': 's', 'parlay': 'p', '3x4_equal': '3'}
PAYCOL = {'singles3': 'pay_s', 'parlay': 'pay_p', '3x4_equal': 'pay_3'}
EVCOL = {'singles3': 'ev_s', 'parlay': 'ev_p', '3x4_equal': 'ev_3'}
E2COL = {'singles3': 'e2_s', 'parlay': 'e2_p', '3x4_equal': 'e2_3'}

def select_policy(train):
    rows = []
    for sc in SCENARIOS:
        for cell, g in train.groupby('cell'):
            n = len(g)
            if n < MIN_CELL_TRAIN:
                continue
            evs = {a: float(g[f'{EVCOL[a]}_{sc}'].mean()) for a in ARCHS}
            best = max(ARCHS, key=lambda a: evs[a])
            if evs[best] <= 1.0:
                continue
            rows.append({'scenario': sc, 'cell': cell, 'n_train': n, 'arch': best,
                         'model_ev_train': evs[best], 'ev_singles_train': evs['singles3'],
                         'ev_parlay_train': evs['parlay'], 'ev_3x4_train': evs['3x4_equal'],
                         'actual_roi_train_best': float(g[f"{PAYCOL[best]}_{sc}"].mean() - 1.0)})
    return pd.DataFrame(rows)

def eval_policy(df, policy, scenario):
    pol = policy[policy.scenario == scenario]
    if len(pol) == 0:
        return pd.DataFrame(), pd.DataFrame()
    m = df.merge(pol[['cell', 'arch']], on='cell', how='inner')
    if len(m) == 0:
        return pd.DataFrame(), pd.DataFrame()
    archs = m['arch'].to_numpy()
    pay = np.zeros(len(m))
    ev = np.zeros(len(m))
    for a in ARCHS:
        mask = archs == a
        if mask.any():
            pay[mask] = m.loc[mask, f'{PAYCOL[a]}_{scenario}'].to_numpy()
            ev[mask] = m.loc[mask, f'{EVCOL[a]}_{scenario}'].to_numpy()
    m['pay'] = pay; m['model_ev'] = ev
    m['net'] = m['pay'] - 1.0
    # summarize by cell/arch
    rows = []
    for (cell, arch), g in m.groupby(['cell', 'arch']):
        rows.append({'scenario': scenario, 'cell': cell, 'arch': arch, 'n': len(g),
                     'mean_pay': float(g['pay'].mean()), 'roi': float(g['net'].mean()),
                     'mean_model_ev': float(g['model_ev'].mean()),
                     'p_any_return': float((g['pay'] > 0).mean()),
                     'p_recover': float((g['pay'] >= 1.0).mean())})
    overall = [{'scenario': scenario, 'n': len(m), 'mean_pay': float(m['pay'].mean()),
                'roi': float(m['net'].mean()), 'mean_model_ev': float(m['model_ev'].mean()),
                'p_any_return': float((m['pay'] > 0).mean()), 'p_recover': float((m['pay'] >= 1.0).mean()),
                'n_cells': int(m['cell'].nunique())}]
    return pd.DataFrame(rows), pd.DataFrame(overall)

def eval_all_arch(df, scenario):
    rows = []
    for a in ARCHS:
        pay = df[f'{PAYCOL[a]}_{scenario}'].to_numpy()
        ev = df[f'{EVCOL[a]}_{scenario}'].to_numpy()
        rows.append({'scenario': scenario, 'arch': a, 'n': len(df), 'mean_pay': float(pay.mean()),
                     'roi': float((pay - 1).mean()), 'mean_model_ev': float(ev.mean()),
                     'p_any_return': float((pay > 0).mean()), 'p_recover': float((pay >= 1).mean())})
    return rows

if __name__ == '__main__':
    df, costs_all = prep()
    df = add_model(df, costs_all)
    df.to_parquet(WORK / 'eval_sets.parquet', index=False)
    train = df[df.era == 'train']
    oos = df[df.era == 'oos_hist']
    f3 = df[df.era == 'f3']
    policy = select_policy(train)
    policy.to_csv(WORK / 'policy_train.csv', index=False)
    print('POLICY:\n', policy.groupby(['scenario', 'arch']).size())
    allrows = []; eval_oos = []; eval_f3 = []; cell_oos = []; cell_f3 = []
    for sc in SCENARIOS:
        allrows += eval_all_arch(oos, sc)
        allrows += eval_all_arch(f3, sc)
        _, o = eval_policy(oos, policy, sc)
        _, ff = eval_policy(f3, policy, sc)
        eval_oos.append(o); eval_f3.append(ff)
        co, _ = eval_policy(oos, policy, sc)
        cf, _ = eval_policy(f3, policy, sc)
        cell_oos.append(co); cell_f3.append(cf)
    all_df = pd.DataFrame(allrows)
    all_df['era'] = 'oos_hist' if len(all_df) else ''
    # fix era labels explicitly
    allrows = []
    for sc in SCENARIOS:
        for era_name, era_df in [('oos_hist', oos), ('f3', f3)]:
            for r in eval_all_arch(era_df, sc):
                r['era'] = era_name; allrows.append(r)
    pd.DataFrame(allrows).to_csv(WORK / 'eval_all_arch.csv', index=False)
    eo = pd.concat(eval_oos, ignore_index=True) if eval_oos else pd.DataFrame()
    ef = pd.concat(eval_f3, ignore_index=True) if eval_f3 else pd.DataFrame()
    if len(eo): eo.to_csv(WORK / 'eval_oos_policy.csv', index=False)
    if len(ef): ef.to_csv(WORK / 'eval_f3_policy.csv', index=False)
    co = pd.concat(cell_oos, ignore_index=True) if cell_oos else pd.DataFrame()
    cf = pd.concat(cell_f3, ignore_index=True) if cell_f3 else pd.DataFrame()
    if len(co): co.to_csv(WORK / 'eval_oos_cells.csv', index=False)
    if len(cf): cf.to_csv(WORK / 'eval_f3_cells.csv', index=False)
    print('ALL ARCH OOS/F3:\n', pd.DataFrame(allrows).to_string(index=False))
    print('POLICY OOS:\n', eo.to_string(index=False))
    print('POLICY F3:\n', ef.to_string(index=False))
