#!/usr/bin/env python3
"""Ask-conditional informativeness of served model_p (paper only, descriptive, exposed, CLOSED sample).

Pre-registered in PREREG.md (commit ea479cced) BEFORE scoring. See PREREG.md for every definition.
Usage:  python3 ask_conditional.py            real run (writes CSVs, registers looks in the shared ledger)
        python3 ask_conditional.py --dry      synthetic outcomes (y ~ Bernoulli(ask)), B=40, writes to dry/, no ledger.
Do not edit NBA predict, candidate-builder, cal_prob, frozen scripts, live DBs or daemons.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REL = ROOT / 'research' / 'model_continuous' / 'reliability_075_095_2026-12-02' / 'reliability.py'
sys.path.insert(0, str(ROOT / 'research' / 'model_continuous'))

spec = importlib.util.spec_from_file_location('rel_mod', REL)
rel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rel)

DRY = '--dry' in sys.argv
SEED = 20261203
B = 40 if DRY else 2000
OUT = HERE / ('dry' if DRY else '.')
OUT.mkdir(exist_ok=True)
SAMPLE = 'klegs_reliability_075_095_nov6_27'
ROUND = 'ask_conditional_floor_20261202'
MAIN, BARRED = rel.MAIN, rel.BARRED
TRAIN = ('2026-11-06', '2026-11-17')
TEST = ('2026-11-18', '2026-11-27')
LG = ('nba', 'nhl')
GRID = np.round(np.arange(0.50, 0.9951, 0.005), 3)
REFM = (0.80, 0.85, 0.90)
POINTS = ((0.80, 0.75), (0.85, 0.80), (0.90, 0.85), (0.80, 0.70))
ELIG = dict(n=300, games=30, minclass=30)


# ---------------------------------------------------------------- helpers
def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 0.01, 0.99)
    return np.log(p / (1 - p))


def sig(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def irls(X, y, w, beta0=None, iters=40):
    k = X.shape[1]
    beta = np.zeros(k) if beta0 is None else beta0.copy()
    ridge = np.zeros(k)
    ridge[-1] = 0  # slopes only get ridge below
    for j in range(k):
        ridge[j] = 1e-8
    for _ in range(iters):
        eta = X @ beta
        mu = np.clip(sig(eta), 1e-9, 1 - 1e-9)
        W = w * mu * (1 - mu) + 1e-12
        z = eta + (y - mu) / (mu * (1 - mu))
        A = (X * W[:, None]).T @ X + np.diag(ridge)
        nb = np.linalg.solve(A, (X * W[:, None]).T @ z)
        if np.max(np.abs(nb - beta)) < 1e-9:
            beta = nb
            break
        beta = nb
    return beta


class Design:
    """kind 'plain': [1, la, lm]; 'fe': family-side dummies + la + lm. ask-only drops lm."""

    def __init__(self, df, fe):
        self.fe = fe
        if fe:
            self.cells = sorted((df.family + '|' + df.side).unique())
        else:
            self.cells = ['_']
        self.share = (np.ones(1) if not fe else
                      np.array([(df.family + '|' + df.side == c).mean() for c in self.cells]))

    def X(self, df, with_model):
        la = logit(df.ask.to_numpy())
        cols = []
        if self.fe:
            key = (df.family + '|' + df.side).to_numpy()
            for c in self.cells:
                cols.append((key == c).astype(float))
        else:
            cols.append(np.ones(len(df)))
        cols.append(la)
        if with_model:
            cols.append(logit(df.model_p.to_numpy()))
        return np.column_stack(cols)

    def predict_point(self, beta, with_model, m, a):
        """p* at model m, ask a (arrays broadcast on a). Intercept mix = sample shares."""
        k = len(self.cells)
        alphas = beta[:k]
        b = beta[k]
        c = beta[k + 1] if with_model else 0.0
        a = np.asarray(a, dtype=float)
        eta = alphas[:, None] + b * logit(a)[None, :] + (c * logit(m) if with_model else 0.0)
        return (self.share[:, None] * sig(eta)).sum(0)


def cl_index(df):
    g, inv = np.unique(df.game.to_numpy(), return_inverse=True)
    return inv, len(g)


def pct(arr, q=(2.5, 97.5)):
    arr = np.asarray(arr, dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) < 20:
        return [None, None]
    return [float(x) for x in np.percentile(arr, q)]


def boot_p(arr):
    arr = np.asarray(arr, dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return None
    return max(2 * min(float((arr >= 0).mean()), float((arr <= 0).mean())), 1.0 / (len(arr) + 1))


def floor_from_curve(curve):
    """smallest grid ask such that curve >= 0.80 for every grid ask >= it; None if none."""
    ok = curve >= 0.80
    if not ok[-1]:
        return None
    bad = np.where(~ok)[0]
    i = 0 if len(bad) == 0 else bad[-1] + 1
    return float(GRID[i])


def ok_ci(est, ci):
    return ci[0] is not None and ci[0] < est < ci[1]


# ---------------------------------------------------------------- data
def load():
    raw, u, notes = rel.load_universe()
    u = u[u.league.isin(LG)].copy()
    if DRY:
        rng = np.random.default_rng(1)
        u['y'] = (rng.random(len(u)) < u.ask.to_numpy()).astype(int)
    M = u[(u.day >= MAIN[0]) & (u.day <= MAIN[1])].copy()
    Bd = u[(u.day >= BARRED[0]) & (u.day <= BARRED[1])].copy()
    return u, M, Bd, notes


# ---------------------------------------------------------------- (A)
STRATA = [
    ('s1_d<=0', lambda d, m, a: d <= 0),
    ('s2_0<d<=0.03', lambda d, m, a: (d > 0) & (d <= 0.03)),
    ('s3_0.03<d<=0.05', lambda d, m, a: (d > 0.03) & (d <= 0.05)),
    ('s4_d>0.05', lambda d, m, a: d > 0.05),
    ('s5_d>0.10', lambda d, m, a: d > 0.10),
    ('RULE_m>=.80&a<.80', lambda d, m, a: (m >= 0.80) & (a < 0.80)),
    ('ALL', lambda d, m, a: np.ones(len(d), bool)),
]
FAMS_NBA = ['player_assists', 'player_points', 'player_points_rebounds_assists', 'player_rebounds', 'player_threes']


def groups_A(S):
    g = [('ALL_nba+nhl', S)]
    for lg in LG:
        g.append((f'{lg}', S[S.league == lg]))
    for lg in LG:
        for sd in rel.SIDES:
            g.append((f'{lg}|{sd}', S[(S.league == lg) & (S.side == sd)]))
    N = S[S.league == 'nba']
    for f in FAMS_NBA:
        for sd in rel.SIDES:
            g.append((f'nba|{f}|{sd}', N[(N.family == f) & (N.side == sd)]))
    for f in FAMS_NBA:
        g.append((f'nba|{f}|both', N[N.family == f]))
    return g


def run_A(S, window_label, formal):
    rows = []
    d_all = (S.model_p - S.ask).to_numpy()
    S = S.assign(_d=d_all)
    for gname, G in groups_A(S):
        for sname, fn in STRATA:
            if len(G):
                sel = fn(G._d.to_numpy(), G.model_p.to_numpy(), G.ask.to_numpy())
                T = G[sel]
            else:
                T = G
            r = rel.boot_metrics(T, 'model_p') if len(T) else dict(n=0, n_games=0, n_days=0, thin=True)
            r.update(window=window_label, group=gname, stratum=sname, formal=formal,
                     cell=f'{gname}|{sname}')
            rows.append(r)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- (B)(C)(D)
def models(M):
    S = M[M.model_p >= 0.75]
    R1 = {}
    R1['P_ALL'] = (S, False)
    R1['P_YES'] = (S[S.side == 'yes'], False)
    R1['P_NO'] = (S[S.side == 'no'], False)
    R1['L_NBA'] = (S[S.league == 'nba'], False)
    R1['L_NHL'] = (S[S.league == 'nhl'], False)
    for f in FAMS_NBA:
        for sd in rel.SIDES:
            R1[f'nba|{f}|{sd}'] = (S[(S.league == 'nba') & (S.family == f) & (S.side == sd)], False)
    R1['P_FE'] = (S, True)
    out = {f'R1:{k}': (v[0], v[1], 'R1') for k, v in R1.items()}
    out['R2:P_ALL'] = (M, False, 'R2')
    out['R2:P_YES'] = (M[M.side == 'yes'], False, 'R2')
    out['R2:P_NO'] = (M[M.side == 'no'], False, 'R2')
    return out


def eligible(df):
    if len(df) == 0:
        return False
    w = int(df.y.sum())
    return bool(len(df) >= ELIG['n'] and df.game.nunique() >= ELIG['games']
                and min(w, len(df) - w) >= ELIG['minclass'])


def ll_vec(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit_model(df, fe, with_model, des, w=None, beta0=None):
    X = des.X(df, with_model)
    return irls(X, df.y.to_numpy(float), np.ones(len(df)) if w is None else w, beta0)


def run_model(name, df, fe, sample):
    """Full-sample fit + bootstrap + OOS for one regression model."""
    rec = dict(model=name, sample=sample, fe=fe, n=int(len(df)),
               n_games=int(df.game.nunique()) if len(df) else 0,
               n_days=int(df.day.nunique()) if len(df) else 0,
               wins=int(df.y.sum()) if len(df) else 0)
    rec['eligible'] = eligible(df)
    pred_rows, floor_rows, oos = [], [], None
    if not rec['eligible']:
        return rec, pred_rows, floor_rows, oos
    des = Design(df, fe)
    y = df.y.to_numpy(float)
    b3 = fit_model(df, fe, True, des)
    b2 = fit_model(df, fe, False, des)
    k = len(des.cells)
    rec.update(b=float(b3[k]), c=float(b3[k + 1]), b_plus_c=float(b3[k] + b3[k + 1]),
               b0=float(b2[k]), a=float(b3[0]) if not fe else None, a0=float(b2[0]) if not fe else None)
    X3, X2 = des.X(df, True), des.X(df, False)
    rec['ll_askmodel_in'] = float(ll_vec(sig(X3 @ b3), y).mean())
    rec['ll_askonly_in'] = float(ll_vec(sig(X2 @ b2), y).mean())
    rec['ll_ask_in'] = float(ll_vec(df.ask.to_numpy(), y).mean())
    rec['ll_model_in'] = float(ll_vec(df.model_p.to_numpy(), y).mean())
    inv, G = cl_index(df)
    rng = np.random.default_rng(SEED)
    bb, cc, bpc, b0s = [], [], [], []
    n_pt = len(POINTS)
    P3 = np.full((B, n_pt), np.nan)
    P2 = np.full((B, n_pt), np.nan)
    C3 = np.full((B, len(REFM), len(GRID)), np.nan)
    C2 = np.full((B, len(GRID)), np.nan)
    for i in range(B):
        cnt = np.bincount(rng.integers(0, G, G), minlength=G).astype(float)
        w = cnt[inv]
        try:
            q3 = irls(X3, y, w, b3)
            q2 = irls(X2, y, w, b2)
        except np.linalg.LinAlgError:
            continue
        bb.append(q3[k]); cc.append(q3[k + 1]); bpc.append(q3[k] + q3[k + 1]); b0s.append(q2[k])
        for j, (m0, a0) in enumerate(POINTS):
            P3[i, j] = des.predict_point(q3, True, m0, np.array([a0]))[0]
            P2[i, j] = des.predict_point(q2, False, m0, np.array([a0]))[0]
        for j, m0 in enumerate(REFM):
            C3[i, j] = des.predict_point(q3, True, m0, GRID)
        C2[i] = des.predict_point(q2, False, 0.85, GRID)
    rec['b_ci'] = pct(bb); rec['c_ci'] = pct(cc); rec['b_plus_c_ci'] = pct(bpc); rec['b0_ci'] = pct(b0s)
    rec['c_p_boot'] = boot_p(cc)
    rec['n_boot_ok'] = int(len(cc))
    # (C)
    for j, (m0, a0) in enumerate(POINTS):
        e3 = float(des.predict_point(b3, True, m0, np.array([a0]))[0])
        e2 = float(des.predict_point(b2, False, m0, np.array([a0]))[0])
        pr = dict(model=name, sample=sample, model_p0=m0, ask0=a0, p_star_askmodel=e3, p_star_ci=pct(P3[:, j]),
                  p_star_askonly=e2, p_star_askonly_ci=pct(P2[:, j]))
        # empirical window (R1 only: group frame is the S75 subset)
        win = df[((df.model_p - m0).abs() <= 0.02) & ((df.ask - a0).abs() <= 0.02)]
        if len(win):
            wm = rel.boot_metrics(win, 'model_p')
            pr.update(win_n=wm['n'], win_n_games=wm['n_games'], win_n_days=wm['n_days'], win_hit=wm['hit'],
                      win_mean_ask=wm['mean_ask'], win_mean_model=wm['mean_model_p'],
                      win_hit_ci=pct_hit(win), win_thin=wm['thin'])
        else:
            pr.update(win_n=0, win_n_games=0, win_n_days=0, win_hit=None, win_thin=True)
        pred_rows.append(pr)
    # (D) floors
    for j, m0 in enumerate(REFM):
        pt = des.predict_point(b3, True, m0, GRID)
        lb = np.nanpercentile(C3[:, j], 2.5, axis=0)
        floor_rows.append(dict(model=name, sample=sample, ref_model=m0,
                               floor_askmodel_pt=floor_from_curve(pt), floor_askmodel_lb=floor_from_curve(lb)))
    pt2 = des.predict_point(b2, False, 0.85, GRID)
    lb2 = np.nanpercentile(C2, 2.5, axis=0)
    floor_rows.append(dict(model=name, sample=sample, ref_model='askonly',
                           floor_askmodel_pt=floor_from_curve(pt2), floor_askmodel_lb=floor_from_curve(lb2)))
    # OOS
    oos = run_oos(name, df, fe, sample)
    return rec, pred_rows, floor_rows, oos


def pct_hit(S):
    g = S.groupby('game', sort=False).agg(n=('y', 'size'), ys=('y', 'sum'))
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(g), size=(B, len(g)))
    h = g.ys.values[idx].sum(1) / g.n.values[idx].sum(1)
    return pct(h)


def run_oos(name, df, fe, sample):
    tr = df[(df.day >= TRAIN[0]) & (df.day <= TRAIN[1])]
    te = df[(df.day >= TEST[0]) & (df.day <= TEST[1])]
    rec = dict(model=name, sample=sample, n_train=int(len(tr)), n_test=int(len(te)),
               n_test_games=int(te.game.nunique()) if len(te) else 0,
               n_test_days=int(te.day.nunique()) if len(te) else 0)
    wtr = int(tr.y.sum()) if len(tr) else 0
    if len(tr) < 150 or min(wtr, len(tr) - wtr) < 15 or len(te) < 50:
        rec['status'] = 'skipped_insufficient_train_or_test'
        return rec
    des = Design(tr, fe)
    # test cells absent from train -> drop those rows (FE only)
    if fe:
        keep = (te.family + '|' + te.side).isin(des.cells)
        te = te[keep]
    b3 = fit_model(tr, fe, True, des)
    b2 = fit_model(tr, fe, False, des)
    # train-fit intercepts per cell are used directly (row-level prediction, not mix)
    X3, X2 = des.X(te, True), des.X(te, False)
    yt = te.y.to_numpy(float)
    preds = dict(ASK=te.ask.to_numpy(), MODEL=te.model_p.to_numpy(), ASKFIT=sig(X2 @ b2), ASKMODEL=sig(X3 @ b3))
    L = {k: ll_vec(v, yt) for k, v in preds.items()}
    Br = {k: (v - yt) ** 2 for k, v in preds.items()}
    for k in preds:
        rec[f'll_{k}'] = float(L[k].mean())
        rec[f'brier_{k}'] = float(Br[k].mean())
    rec['train_b'] = float(b3[len(des.cells)]); rec['train_c'] = float(b3[len(des.cells) + 1])
    inv, G = cl_index(te)
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, G, size=(B, G))
    nn = np.bincount(inv, minlength=G).astype(float)
    for tag, (p1, p2) in dict(askmodel_vs_askfit=('ASKMODEL', 'ASKFIT'), model_vs_ask=('MODEL', 'ASK'),
                              askfit_vs_ask=('ASKFIT', 'ASK')).items():
        for met, D in (('ll', L), ('brier', Br)):
            dg = np.bincount(inv, weights=D[p1] - D[p2], minlength=G)
            est = float(dg.sum() / nn.sum())
            bs = dg[idx].sum(1) / nn[idx].sum(1)
            ci = pct(bs)
            rec[f'd{met}_{tag}'] = est
            rec[f'd{met}_{tag}_ci'] = ci
    rec['status'] = 'ok'
    return rec


# ---------------------------------------------------------------- (D) classification
def classify(models_df, strata_df, preds_df):
    rows = []
    P_FE = models_df[models_df.model == 'R1:P_FE'].iloc[0]
    for _, r in models_df[models_df['sample'] == 'R1'].iterrows():
        nm = r.model
        if nm in ('R1:P_ALL', 'R1:P_YES', 'R1:P_NO', 'R1:L_NBA', 'R1:P_FE'):
            continue
        key = nm.replace('R1:', '')
        gname = key if key != 'L_NHL' else 'nhl'
        if key == 'L_NHL':
            gname = 'nhl'
        elig = bool(r.eligible)
        row = dict(model=nm, group=gname, eligible=elig)
        s4 = strata_df[(strata_df.window == 'main') & (strata_df.group == gname) & (strata_df.stratum == 's4_d>0.05')]
        s4 = s4.iloc[0] if len(s4) else None
        row['s4_n'] = None if s4 is None else s4.get('n')
        row['s4_n_games'] = None if s4 is None else s4.get('n_games')
        row['s4_hit_minus_model_pts'] = None if s4 is None else s4.get('hit_minus_p_pts')
        row['s4_thin'] = None if s4 is None else s4.get('thin')
        if elig:
            c_ci = r.c_ci
            incl0 = (c_ci[0] is None) or (c_ci[0] <= 0 <= c_ci[1])
            pp = preds_df[(preds_df.model == nm) & (preds_df.model_p0 == 0.80) & (preds_df.ask0 == 0.75)].iloc[0]
            p_star = pp.p_star_askmodel
            row.update(c=r.c, c_lo=c_ci[0], c_hi=c_ci[1], p_star_080_075=p_star)
            s4m = row['s4_hit_minus_model_pts']
            s4_bad = (s4m is not None and pd.notna(s4m) and s4m < -3.0)
            if incl0:
                cls = 'ASK_CONDITIONAL'
            elif p_star < 0.78 or s4_bad:
                cls = 'SHRINK'
            else:
                cls = 'RAW'
                if row['s4_thin'] is None or bool(row['s4_thin']) or pd.isna(s4m):
                    cls = 'SHRINK'
            row['class'] = cls
            row['floor_source'] = 'P_FE_fallback' if False else nm
        else:
            row['class'] = 'ASK_CONDITIONAL'
            row['floor_source'] = 'R1:P_FE (ineligible family, conservative default)'
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- main
def main():
    u, M, Bd, notes = load()
    print('MAIN rows', len(M), 'S75', int((M.model_p >= 0.75).sum()), 'BARRED rows', len(Bd), 'dry', DRY)
    S75 = M[M.model_p >= 0.75]
    # (A)
    A_main = run_A(S75, 'main', True)
    A_bar = run_A(Bd[Bd.model_p >= 0.75], 'barred', False)
    assert len(A_main) == 154, len(A_main)
    A = pd.concat([A_main, A_bar], ignore_index=True)
    # own Holm
    from look_ledger import _holm
    for col, pcol in (('ask', 'p_hit_minus_ask'), ('model', 'p_hit_minus_p')):
        sel = A.window == 'main'
        ps = A.loc[sel, pcol].fillna(1.0).to_numpy(dtype=float)
        ps = np.where(A.loc[sel, 'n'].to_numpy() < 2, 1.0, ps)
        A.loc[sel, f'holm_p_{col}'] = _holm(list(ps))
    A.to_csv(OUT / 'strata.csv', index=False)
    # (B)(C)(D)
    ms = models(M)
    assert len(ms) == 19
    mrecs, prow, frow, orow = [], [], [], []
    for name, (df, fe, sample) in ms.items():
        rec, pr, fr, oo = run_model(name, df, fe, sample)
        mrecs.append(rec); prow += pr; frow += fr
        if oo is not None:
            orow.append(oo)
        print(name, 'n', rec['n'], 'elig', rec['eligible'], 'b', rec.get('b'), 'c', rec.get('c'), 'c_ci', rec.get('c_ci'))
    MD = pd.DataFrame(mrecs)
    ps = MD.c_p_boot.fillna(1.0).to_numpy(dtype=float)
    MD['holm_p_c'] = _holm(list(ps))
    PD_ = pd.DataFrame(prow)
    FD = pd.DataFrame(frow)
    OD = pd.DataFrame(orow)
    MD.to_csv(OUT / 'regression.csv', index=False)
    PD_.to_csv(OUT / 'calibrated_p_points.csv', index=False)
    FD.to_csv(OUT / 'floor_asks.csv', index=False)
    OD.to_csv(OUT / 'oos_split.csv', index=False)
    CL = classify(MD, A, PD_)
    # shrink multiplier and merge floors
    mult = []
    for _, r in CL.iterrows():
        g = r.group
        key = g
        if g == 'nhl':
            T = S75[S75.league == 'nhl']
        else:
            _, f, sd = g.split('|')
            T = S75[(S75.league == 'nba') & (S75.family == f) & (S75.side == sd)]
        mult.append(float(T.y.mean() / T.model_p.mean()) if len(T) else None)
    CL['shrink_mult'] = mult
    fl = []
    for _, r in CL.iterrows():
        src = r.model if r.eligible else 'R1:P_FE'
        F = FD[FD.model == src]
        def get(ref, col):
            x = F[F.ref_model.astype(str) == str(ref)]
            return None if x.empty else x.iloc[0][col]
        r_floor_pt = get(0.85, 'floor_askmodel_pt')
        r_floor_lb = get(0.85, 'floor_askmodel_lb')
        ao_pt = get('askonly', 'floor_askmodel_pt')
        ao_lb = get('askonly', 'floor_askmodel_lb')
        if r['class'] == 'ASK_CONDITIONAL':
            rec_floor, rec_lb = ao_pt, ao_lb
        else:
            rec_floor, rec_lb = r_floor_pt, r_floor_lb
        fl.append(dict(recommended_ask_floor=rec_floor, recommended_ask_floor_conservative=rec_lb,
                       askmodel_floor_m080=get(0.80, 'floor_askmodel_pt'), askmodel_floor_m085=r_floor_pt,
                       askmodel_floor_m090=get(0.90, 'floor_askmodel_pt'), askonly_floor=ao_pt, askonly_floor_lb=ao_lb))
    CL = pd.concat([CL.reset_index(drop=True), pd.DataFrame(fl)], axis=1)
    CL.to_csv(OUT / 'family_floor_recommendation.csv', index=False)
    # barred sanity: pooled P_ALL fit applied to barred legs
    sanity = barred_sanity(M, Bd)
    pd.DataFrame(sanity).to_csv(OUT / 'barred_sanity.csv', index=False)
    meta = dict(dry=DRY, B=B, seed=SEED, main_rows=int(len(M)), s75_rows=int(len(S75)),
                s75_games=int(S75.game.nunique()), s75_days=int(S75.day.nunique()),
                n_models=int(len(MD)), n_eligible=int(MD.eligible.sum()), n_cells_A=int(len(A_main)),
                universe_notes=notes)
    (OUT / 'results_meta.json').write_text(json.dumps(meta, indent=1, default=str) + '\n')
    if DRY:
        import tempfile, look_ledger
        td = Path(tempfile.mkdtemp())
        look_ledger.LEDGER = td / 'LL.jsonl'
        look_ledger.OUTPUT = td / 'LC.md'
        register(A_main, MD, PD_, OD)
        print('dry ledger rows', sum(1 for _ in open(td / 'LL.jsonl')),
              'with effect', sum(1 for l in open(td / 'LL.jsonl') if '"effect": null' not in l))
    else:
        register(A_main, MD, PD_, OD)
    print('done')


def barred_sanity(M, Bd):
    S = M[M.model_p >= 0.75]
    des = Design(S, False)
    b3 = fit_model(S, False, True, des)
    b2 = fit_model(S, False, False, des)
    out = []
    T = Bd[Bd.model_p >= 0.75]
    for nm, sel in (('S75_all', np.ones(len(T), bool)), ('RULE', ((T.model_p >= .80) & (T.ask < .80)).to_numpy()),
                    ('d>0.05', ((T.model_p - T.ask) > .05).to_numpy())):
        X = T[sel]
        if len(X) == 0:
            out.append(dict(subset=nm, n=0)); continue
        m = rel.boot_metrics(X, 'model_p')
        out.append(dict(subset=nm, n=m['n'], n_games=m['n_games'], n_days=m['n_days'], thin=m['thin'],
                        hit=m['hit'], mean_ask=m['mean_ask'], mean_model=m['mean_model_p'],
                        mean_pred_askonly=float(sig(des.X(X, False) @ b2).mean()),
                        mean_pred_askmodel=float(sig(des.X(X, True) @ b3).mean()),
                        hit_ci=pct_hit(X)))
    return out


def register(A_main, MD, PD_, OD):
    from look_ledger import register_look, render
    n_reg = 0
    for _, r in A_main.iterrows():
        n = int(r.n) if pd.notna(r.n) else 0
        for metric, est, ci, ok in (('hit-ask', 'hit_minus_ask_pts', 'ci_hit_minus_ask_pts', 'ci_hit_minus_ask_ok'),
                                    ('hit-model', 'hit_minus_p_pts', 'ci_hit_minus_p_pts', 'ci_hit_minus_p_ok')):
            v = f'A|{metric}|{r.cell}'
            if n >= 2 and bool(r.get(ok) is True or r.get(ok) is np.True_) and isinstance(r.get(ci), list):
                register_look(SAMPLE, ROUND, v, float(r[est]), [float(r[ci][0]), float(r[ci][1])], n)
            else:
                register_look(SAMPLE, ROUND, v, None, None, n)
            n_reg += 1
    for _, r in MD.iterrows():
        n = int(r.n)
        v = f'B|c|{r.model}'
        if r.eligible and ok_ci(r.c, r.c_ci):
            register_look(SAMPLE, ROUND, v, float(r.c), [float(x) for x in r.c_ci], n)
        else:
            register_look(SAMPLE, ROUND, v, None, None, n)
        n_reg += 1
    for _, r in MD.iterrows():
        o = OD[OD.model == r.model] if len(OD) else OD
        v = f'B|dLL_askmodel_vs_askfit_milli|{r.model}'
        n = int(o.iloc[0].n_test) if len(o) else 0
        if len(o) and o.iloc[0].get('status') == 'ok':
            e = 1000 * float(o.iloc[0].dll_askmodel_vs_askfit)
            ci = [1000 * x if x is not None else None for x in o.iloc[0].dll_askmodel_vs_askfit_ci]
            if ci[0] is not None and ci[0] < e < ci[1]:
                register_look(SAMPLE, ROUND, v, e, ci, n)
            else:
                register_look(SAMPLE, ROUND, v, None, None, n)
        else:
            register_look(SAMPLE, ROUND, v, None, None, n)
        n_reg += 1
    for _, r in MD[MD['sample'] == 'R1'].iterrows():
        for (m0, a0) in POINTS:
            sub = PD_[(PD_.model == r.model) & (PD_.model_p0 == m0) & (PD_.ask0 == a0)] if len(PD_) else PD_
            v1 = f'C|p*_askmodel-m0_pts|{r.model}|m{m0}_a{a0}'
            v2 = f'C|win_hit-m0_pts|{r.model}|m{m0}_a{a0}'
            if len(sub):
                s = sub.iloc[0]
                e = 100 * (s.p_star_askmodel - m0)
                ci = [100 * (x - m0) if x is not None else None for x in s.p_star_ci]
                if ci[0] is not None and ci[0] < e < ci[1]:
                    register_look(SAMPLE, ROUND, v1, e, ci, int(r.n))
                else:
                    register_look(SAMPLE, ROUND, v1, None, None, int(r.n))
                if s.win_n and s.win_n >= 2 and s.win_hit_ci and s.win_hit_ci[0] is not None:
                    e2 = 100 * (s.win_hit - m0)
                    c2 = [100 * (x - m0) for x in s.win_hit_ci]
                    if c2[0] < e2 < c2[1]:
                        register_look(SAMPLE, ROUND, v2, e2, c2, int(s.win_n))
                    else:
                        register_look(SAMPLE, ROUND, v2, None, None, int(s.win_n))
                else:
                    register_look(SAMPLE, ROUND, v2, None, None, int(s.win_n or 0))
            else:
                register_look(SAMPLE, ROUND, v1, None, None, int(r.n))
                register_look(SAMPLE, ROUND, v2, None, None, 0)
            n_reg += 2
    render()
    print('registered looks', n_reg)


if __name__ == '__main__':
    main()
