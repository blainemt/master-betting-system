#!/usr/bin/env python3
"""Offset refit of the BLEND calibrator: logit(p) = logit(ask) + a + b*(logit(model_p) - logit(ask)).
Train legs dated <= TRAIN_END, test legs in (TRAIN_END, TEST_END]. Clustered-by-game bootstrap. Pure numpy; reads CSVs from build_dataset.py.
Writes fit.json. Seed fixed. Ridge lambda=0.1 on (a,b) toward 0 (= toward the ask) only for numerical stability.
"""
import csv, json, sys, math
import numpy as np
from pathlib import Path
HERE = Path(__file__).resolve().parent
TRAIN_END, TEST_END = '2026-12-05', '2026-12-08'
NB = 2000; LAM = 0.1; EPS = 1e-3
BL = json.load(open('/workspace/master-betting/data/iteration/cal_blend_v1.json'))['blend']

lg = lambda p: np.log(np.clip(p, EPS, 1 - EPS) / (1 - np.clip(p, EPS, 1 - EPS)))
sg = lambda z: 1 / (1 + np.exp(-z))

def load(name):
    rows = list(csv.DictReader(open(HERE / name)))
    for r in rows:
        for k in ('ask', 'model_p', 'y'): r[k] = float(r[k])
        r['p_pre'] = float(r['p_pre']) if r.get('p_pre') not in (None, '') else None
        r['fee'] = float(r['fee']) if r.get('fee') not in (None, '') else 0.0
        r['gk'] = r['game'] + '|' + r['date']; r['key'] = ('over' if r['side'] == 'yes' else 'under') + '|' + r['sport']
    return rows

def fit(zq, zm, y, ridge=True):
    d = zm - zq; th = np.zeros(2); X = np.c_[np.ones_like(d), d]
    for _ in range(50):
        p = sg(zq + X @ th); g = X.T @ (p - y) + LAM * th; H = (X * (p * (1 - p))[:, None]).T @ X + LAM * np.eye(2)
        step = np.linalg.solve(H, g); th -= step
        if np.abs(step).max() < 1e-9: break
    return th

def fit_a(zq, y):
    a = 0.0
    for _ in range(50):
        p = sg(zq + a); step = (np.sum(p - y) + LAM * a) / (np.sum(p * (1 - p)) + LAM); a -= step
        if abs(step) < 1e-10: break
    return a

def brier(p, y): return float(np.mean((p - y) ** 2))
def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def arr(rows, mvar):
    ok = [r for r in rows if r[mvar] is not None]
    return ok, np.array([r['ask'] for r in ok]), np.array([r[mvar] for r in ok]), np.array([r['y'] for r in ok]), np.array([r['gk'] for r in ok])

def boot_ab(zq, zm, y, g, rng, nb=NB):
    ug, inv = np.unique(g, return_inverse=True); idx = [np.where(inv == i)[0] for i in range(len(ug))]
    out = []
    for _ in range(nb):
        s = rng.integers(0, len(ug), len(ug)); ii = np.concatenate([idx[i] for i in s])
        out.append(fit(zq[ii], zm[ii], y[ii]))
    o = np.array(out); return np.percentile(o, [2.5, 97.5], axis=0), o

def boot_diff(pa, pb, y, g, rng, nb=NB):
    """CI of Brier(pa)-Brier(pb) and LL diff, resampling test games."""
    ug, inv = np.unique(g, return_inverse=True); idx = [np.where(inv == i)[0] for i in range(len(ug))]
    db, dl = [], []
    for _ in range(nb):
        s = rng.integers(0, len(ug), len(ug)); ii = np.concatenate([idx[i] for i in s])
        db.append(brier(pa[ii], y[ii]) - brier(pb[ii], y[ii])); dl.append(ll(pa[ii], y[ii]) - ll(pb[ii], y[ii]))
    return [float(x) for x in np.percentile(db, [2.5, 97.5])], [float(x) for x in np.percentile(dl, [2.5, 97.5])]

def cell_filter(rows, cell):
    if cell == 'ALL_NBA_NHL': return [r for r in rows if r['sport'] in ('nba', 'nhl')]
    if cell == 'OVER_NBA_NHL': return [r for r in rows if r['sport'] in ('nba', 'nhl') and r['side'] == 'yes']
    if cell == 'UNDER_NBA_NHL': return [r for r in rows if r['sport'] in ('nba', 'nhl') and r['side'] == 'no']
    return [r for r in rows if r['key'] == cell]

def cur_blend(rows, mvar='model_p'):
    p = np.full(len(rows), np.nan)
    for i, r in enumerate(rows):
        if r['key'] in BL:
            a, b, c = BL[r['key']]; p[i] = sg(a + b * lg(np.array(r['model_p'])) + c * lg(np.array(r['ask'])))
    return p

def analyze(rows, mvar, cells, seed=1):
    res = {}
    for cell in cells:
        rr = cell_filter(rows, cell); rr, ask, m, y, g = arr(rr, mvar)
        tr = np.array([r['date'] <= TRAIN_END for r in rr]); te = np.array([TRAIN_END < r['date'] <= TEST_END for r in rr])
        o = dict(n_train=int(tr.sum()), games_train=int(len(set(g[tr]))), n_test=int(te.sum()), games_test=int(len(set(g[te]))))
        if tr.sum() < 40 or len(set(g[tr])) < 5: o['skipped'] = 'train too small (<40 legs or <5 games)'; res[cell] = o; continue
        zq, zm = lg(ask), lg(m); rng = np.random.default_rng(seed)
        th = fit(zq[tr], zm[tr], y[tr]); ci, bo = boot_ab(zq[tr], zm[tr], y[tr], g[tr], rng)
        o.update(a=float(th[0]), b=float(th[1]), a_ci=[float(x) for x in ci[:, 0]], b_ci=[float(x) for x in ci[:, 1]], b_ci_excludes_0=bool(ci[0, 1] > 0 or ci[1, 1] < 0),
                 b_pos_frac_boot=float(np.mean(bo[:, 1] > 0)), train_hit=float(y[tr].mean()), train_ask=float(ask[tr].mean()), train_model=float(m[tr].mean()))
        a0 = fit_a(zq[tr], y[tr]); o['a_only'] = float(a0)
        # in-sample (train) metrics
        pf = sg(zq[tr] + th[0] + th[1] * (zm[tr] - zq[tr])); o['train_brier'] = dict(ask=brier(ask[tr], y[tr]), offset=brier(pf, y[tr]))
        if te.sum() >= 10:
            pa = ask[te]; pf = sg(zq[te] + th[0] + th[1] * (zm[te] - zq[te])); p0 = sg(zq[te] + a0)
            cb = cur_blend([r for r, t in zip(rr, te) if t]); have = ~np.isnan(cb)
            o['test'] = dict(hit=float(y[te].mean()), mean_ask=float(pa.mean()), mean_model=float(m[te].mean()), mean_offset_p=float(pf.mean()),
                             brier=dict(ask=brier(pa, y[te]), offset=brier(pf, y[te]), a_only=brier(p0, y[te])),
                             logloss=dict(ask=ll(pa, y[te]), offset=ll(pf, y[te]), a_only=ll(p0, y[te])))
            if have.any():
                o['test']['brier']['cur_blend'] = brier(cb[have], y[te][have]); o['test']['logloss']['cur_blend'] = ll(cb[have], y[te][have])
                o['test']['brier']['ask_on_blend_rows'] = brier(pa[have], y[te][have]); o['test']['n_blend_rows'] = int(have.sum())
                o['test']['mean_cur_blend'] = float(cb[have].mean())
            bd, ld = boot_diff(pf, pa, y[te], g[te], np.random.default_rng(seed + 1))
            o['test']['brier_diff_offset_minus_ask_ci'] = bd; o['test']['ll_diff_offset_minus_ask_ci'] = ld
            o['test']['brier_diff_offset_minus_ask'] = o['test']['brier']['offset'] - o['test']['brier']['ask']
        # expanding nightly walk-forward (fit on all earlier nights, predict next night; ask if train <40 legs)
        dates = sorted(set(r['date'] for r in rr)); P = np.array(ask, dtype=float); used = np.zeros(len(rr), bool)
        dd = np.array([r['date'] for r in rr])
        for d in dates:
            trn = dd < d; tst = dd == d
            if trn.sum() < 40 or len(set(g[trn])) < 5: continue
            t2 = fit(zq[trn], zm[trn], y[trn]); P[tst] = sg(zq[tst] + t2[0] + t2[1] * (zm[tst] - zq[tst])); used[tst] = True
        if used.sum() >= 10:
            gu = g[used]; bd, ld = boot_diff(P[used], ask[used], y[used], gu, np.random.default_rng(seed + 2))
            o['nightly_wf'] = dict(n=int(used.sum()), games=int(len(set(gu))), first_night=min(dd[used]), brier_ask=brier(ask[used], y[used]), brier_offset=brier(P[used], y[used]),
                                   ll_ask=ll(ask[used], y[used]), ll_offset=ll(P[used], y[used]), brier_diff_ci=bd, ll_diff_ci=ld)
        res[cell] = o
    return res

def cross(real, trk, mvar_r, mvar_t, cell, seed=1):
    """Fit on real legs (all <= Dec 5), test on tracker legs Dec 6-8 (no overlap: real legs are dated <= Dec 4)."""
    a_, ask, m, y, g = arr(cell_filter(real, cell), mvar_r)
    tt = [r for r in cell_filter(trk, cell) if TRAIN_END < r['date'] <= TEST_END]; tt, ask2, m2, y2, g2 = arr(tt, mvar_t)
    if len(a_) < 40 or len(tt) < 10: return None
    th = fit(lg(ask), lg(m), y); zq, zm = lg(ask2), lg(m2); pf = sg(zq + th[0] + th[1] * (zm - zq)); a0 = fit_a(lg(ask), y)
    bd, ld = boot_diff(pf, ask2, y2, g2, np.random.default_rng(seed))
    cb = cur_blend(tt); have = ~np.isnan(cb)
    out = dict(n_fit=len(a_), games_fit=len(set(g)), a=float(th[0]), b=float(th[1]), n_test=len(tt), games_test=len(set(g2)), hit=float(y2.mean()), mean_ask=float(ask2.mean()),
               brier=dict(ask=brier(ask2, y2), offset=brier(pf, y2), a_only=brier(sg(zq + a0), y2)), logloss=dict(ask=ll(ask2, y2), offset=ll(pf, y2)),
               brier_diff_ci=bd, ll_diff_ci=ld)
    if have.any(): out['brier']['cur_blend'] = brier(cb[have], y2[have]); out['logloss']['cur_blend'] = ll(cb[have], y2[have]); out['brier']['ask_on_blend_rows'] = brier(ask2[have], y2[have])
    return out

def gate_diag(rows, mvar, label, seed=3):
    """Does passing the gate select legs that hit above the ask? gate A: model p > ask + fee ; gate B: current blend > ask (NBA/NHL keys only)."""
    out = {}
    for name in ('model_gt_ask_plus_fee', 'cur_blend_gt_ask'):
        for sub in ('ALL_NBA_NHL', 'OVER_NBA_NHL', 'UNDER_NBA_NHL'):
            rr, ask, m, y, g = arr(cell_filter(rows, sub), mvar)
            fee = np.array([r['fee'] for r in rr])
            if name == 'model_gt_ask_plus_fee': keep = m > ask + fee
            else: cb = cur_blend(rr); keep = cb > ask
            rec = {}
            for lab, mask in (('pass', keep), ('fail', ~keep)):
                if mask.sum() == 0: rec[lab] = dict(n=0); continue
                ug, inv = np.unique(g[mask], return_inverse=True); rng = np.random.default_rng(seed); idx = [np.where(inv == i)[0] for i in range(len(ug))]
                ya, aa = y[mask], ask[mask]; d = []
                for _ in range(1000):
                    s = rng.integers(0, len(ug), len(ug)); ii = np.concatenate([idx[i] for i in s]); d.append(ya[ii].mean() - aa[ii].mean())
                rec[lab] = dict(n=int(mask.sum()), games=int(len(ug)), hit=float(ya.mean()), mean_ask=float(aa.mean()), hit_minus_ask=float(ya.mean() - aa.mean()), ci=[float(x) for x in np.percentile(d, [2.5, 97.5])])
            rec['pass_share'] = float(keep.mean()); out[f'{name}|{sub}'] = rec
    return out

if __name__ == '__main__':
    real, trk = load('legs_real.csv'), load('legs_tracker.csv')
    cells = ['over|nba', 'under|nba', 'under|nhl', 'OVER_NBA_NHL', 'UNDER_NBA_NHL', 'ALL_NBA_NHL']
    R = dict(meta=dict(train_end=TRAIN_END, test_end=TEST_END, boots=NB, ridge_lambda=LAM, clip=EPS, current_blend_params=BL))
    R['real_raw_model_p'] = analyze(real, 'model_p', cells)
    R['real_p_pre'] = analyze(real, 'p_pre', cells)
    R['tracker_raw_model_p'] = analyze(trk, 'model_p', cells)
    R['tracker_cal_p'] = analyze(trk, 'p_pre', cells)
    R['cross_real_fit_to_tracker_test_raw'] = {c: cross(real, trk, 'model_p', 'model_p', c) for c in cells}
    R['cross_real_fit_to_tracker_test_prepre'] = {c: cross(real, trk, 'p_pre', 'p_pre', c) for c in cells}
    R['gate_diag_real_p_pre'] = gate_diag(real, 'p_pre', 'real'); R['gate_diag_real_raw'] = gate_diag(real, 'model_p', 'real')
    R['gate_diag_tracker_cal_p'] = gate_diag(trk, 'p_pre', 'trk'); R['gate_diag_tracker_raw'] = gate_diag(trk, 'model_p', 'trk')
    json.dump(R, open(HERE / 'fit.json', 'w'), indent=1)
    print('done')
