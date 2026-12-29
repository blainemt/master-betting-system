#!/usr/bin/env python3
"""Exp 152 — IDEA-2026-12-02-176: one-factor game-script model for long-ticket joint probability vs independence and vs the
Exp 132 pairwise product.  PAPER / READ-ONLY / EXPLORATORY.  Strategy Lab, Dec 2 2026 ~10:30 PM PT.

Idea fields followed: fit on k_legs Nov 6-27 (saturated rows removed); validate on Nov 28-29 (barred days) and on settled
tickets (Exp 73 legs + Dec 2 real tickets with leg results fetched from public Kalshi GET /markets); metrics = predicted vs
observed D and all-hit count, ticket log score vs independence at ask*h; success = better held-out ticket log score than
independence AND 95% CI width (hi/lo) of the joint-p ratio at 35-50 legs under 2x.

Models (same marginals p = ask*h_cell for all; h_cell = sum(y)/sum(ask) per league|family|side on the TRAIN window, n>=100 else pooled):
  IND   independence.
  PAIR  Exp 132 pairwise product: prod(p) * prod over same-game different-root pairs of L[lg|sidecombo|relation], L = O/E on train,
        keys with < 300 train pairs -> 1; capped at min(p).
  M1    one game factor F~N(0,1), Gaussian copula: leg hits iff lam_c*F + sqrt(1-lam_c^2)*e < Phi^-1(p); lam_c per league|family|side
        (lam = 0.9 tanh(theta)), fit by marginal ML over games (Gauss-Hermite 41 nodes), one random rung per market root.
  M1P   M1 + a nested per-player factor (loading rho per league, sign +YES/-NO), lam,rho = 0.7 tanh(.).
  M2    two game factors: pace (a_c) + margin (b_c * home(+1)/away(-1)), 0.7 tanh each.
Unmodelled legs in tickets (CBB, NBA/NHL game lines, NHL goals, other sports) get loading 0 (independent) and p = ask*0.9841.
Same root + same side legs inside a ticket are collapsed to the tightest rung (nested).
Evaluations:
  E1 held-out per-game log-likelihood of the full leg-outcome vector (one rung per root) - model vs IND.
  E2 held-out same-game random m-leg blocks (m in 2,3,4,6,8,12; 200 draws/game; set A distinct players, set B distinct roots):
     all-hit log loss and Brier, model minus IND, game-clustered bootstrap (and night-clustered on S2).
  T  tickets: held-out (night >= Nov 28; models fit on k_legs days before the night) all-hit log score, full-vector LL, D, all-hit
     count; walk-forward Exp 73 tickets Nov 10-27 (M1 and PAIR refit on days < night).
  CI ratio at 35-50 legs: M1 refit on B=100 game-resampled k_legs (all days), joint ratio M1/IND per ticket.
Splits: S1 train Nov 6-27 / test Nov 28-29 (idea's split); S2 train Nov 6-19 / test Nov 20-29.  Ask ranges R1 [.50,.94] (Exp 132), R2 [.70,.97].
"""
import os, sys, json, math, itertools, time, re
import numpy as np, pandas as pd
from scipy.special import log_ndtr, logsumexp, ndtri
from scipy.optimize import minimize
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..')); ROOT = os.path.abspath(os.path.join(R, '..'))
T0 = time.time(); OUT = dict(exp=152, idea='IDEA-2026-12-02-176', paper=True); CELLS = []
QUICK = '--quick' in sys.argv
def log(*a): print(f'[{time.time()-T0:6.0f}s]', *a, flush=True)
# ---------------------------------------------------------------- data
K0 = pd.read_parquet(os.path.join(R, 'mass_search/data/k_legs.parquet'))
sat = (K0.model_p_raw >= 0.999) | (K0.model_p_raw <= 0.001); OUT['saturated_rows_excluded'] = int(sat.sum()); K0 = K0[~sat].copy()
K0['y'] = K0.y.astype(float); seg = K0.ticker.str.split('-'); K0['evc'] = seg.str[1].str[7:]; K0['tok'] = seg.str[2]
K0['root'] = K0.ticker.str.rsplit('-', n=1).str[0]; K0['cell'] = K0.league + '|' + K0.family + '|' + K0.side
def team_map(evcode, toks):
    best = None
    for la in (2, 3, 4):
        A_, B_ = evcode[:la], evcode[la:]
        if not (2 <= len(B_) <= 4): continue
        ok = sum(1 for t in toks if t.startswith(A_) or t.startswith(B_))
        if best is None or ok > best[0]: best = (ok, A_, B_)
    return best
def add_home(df, gcol, evcol, tokcol, isprop):
    hm = pd.Series(0.0, index=df.index)
    for g, x in df.groupby(gcol):
        props = x[isprop.loc[x.index]]
        bm = team_map(x[evcol].iat[0], set(props[tokcol]))
        if not bm: continue
        _, A_, B_ = bm
        for idx, t, ip in zip(x.index, x[tokcol], isprop.loc[x.index]):
            if ip: hm[idx] = 1.0 if (t.startswith(B_) and not t.startswith(A_)) else -1.0 if t.startswith(A_) else 0.0
    return hm
K0['home'] = add_home(K0, 'game', 'evc', 'tok', K0.family.str.startswith('player_'))
chk = K0[K0.is_home.notna() & (K0.home != 0)]; OUT['home_parse_agreement_with_is_home'] = round(float(((chk.home > 0) == (chk.is_home > 0.5)).mean()), 4)
OUT['k_legs_days'] = sorted(K0.day.unique().tolist())
XG, WG = np.polynomial.hermite_e.hermegauss(41); LWG = np.log(WG / WG.sum())
X2, W2 = np.polynomial.hermite_e.hermegauss(15); LW2 = np.log(W2 / W2.sum())
XP, WP = np.polynomial.hermite_e.hermegauss(11); LWP = np.log(WP / WP.sum())
F1g, F2g = np.meshgrid(X2, X2, indexing='ij'); F1g = F1g.ravel(); F2g = F2g.ravel(); LW22 = (LW2[:, None] + LW2[None, :]).ravel()
HPOOL = 0.9841
def hcells(L):
    g = L.groupby('cell').agg(y=('y', 'sum'), a=('ask', 'sum'), n=('y', 'size')); pooled = float(L.y.sum() / L.ask.sum())
    return (g.y / g.a).where(g.n >= 100, pooled).to_dict(), pooled
def one_per_root(L, seed):
    return L.sample(frac=1.0, random_state=seed).drop_duplicates(['game', 'root']).sort_values(['game', 'tok', 'root']).reset_index(drop=True)
class D: pass
def design(L, cellidx, hc, hpool):
    d = D(); L = L.sort_values(['game', 'tok', 'root']).reset_index(drop=True); d.L = L
    p = np.clip(L.ask.values * L.cell.map(hc).fillna(hpool).values, 0.02, 0.995); d.p = p; d.t = ndtri(p); d.y = L.y.values.astype(float)
    d.c = L.cell.map(cellidx).fillna(-1).astype(int).values
    gcodes, d.g = np.unique(L.game.values, return_inverse=True); d.games = gcodes; d.starts = np.r_[0, np.flatnonzero(np.diff(d.g)) + 1]
    pk = (L.game + '|' + L.tok).values; _, d.pl = np.unique(pk, return_inverse=True)
    # players sorted contiguous (sorted by game, tok)
    d.pstarts = np.r_[0, np.flatnonzero(pk[1:] != pk[:-1]) + 1]; d.pgame = d.g[d.pstarts]
    d.gpstarts = np.r_[0, np.flatnonzero(np.diff(d.pgame)) + 1]
    d.s = np.where(L.side.values == 'yes', 1.0, -1.0); d.h = L.home.values.astype(float); d.night = L.day.values
    return d
# ---------------- M1 (analytic gradient)
def m1_lam(theta, c): th = np.where(c >= 0, theta[np.maximum(c, 0)], 0.0); return 0.9 * np.tanh(th), th
def m1_nll(theta, d, gw=None, ridge=1.0):
    lam, th = m1_lam(theta, d.c); s1 = np.sqrt(1 - lam ** 2)
    z = (d.t[:, None] - lam[:, None] * XG[None, :]) / s1[:, None]; sg = np.where(d.y[:, None] == 1, 1.0, -1.0); u = sg * z
    lp = log_ndtr(u); S = np.add.reduceat(lp, d.starts, axis=0) + LWG; llg = logsumexp(S, axis=1)
    w = np.ones(len(llg)) if gw is None else gw
    post = np.exp(S - llg[:, None]); mills = np.exp(-0.5 * u ** 2 - 0.5 * math.log(2 * math.pi) - lp)
    dz = (lam[:, None] * d.t[:, None] - XG[None, :]) / s1[:, None] ** 3
    dl = (post[d.g] * mills * sg * dz).sum(1) * w[d.g] * 0.9 * (1 - np.tanh(th) ** 2)
    msk = d.c >= 0; grad = np.bincount(d.c[msk], weights=dl[msk], minlength=len(theta))
    return -(w * llg).sum() + 0.5 * ridge * (theta ** 2).sum(), -grad + ridge * theta
def fit_m1(d, nc, gw=None, x0=None):
    # lam = 0 is a stationary point (F sign symmetry), so never start there: two starts (YES +/NO -, all +), keep the better
    if x0 is not None: return minimize(m1_nll, x0, args=(d, gw), jac=True, method='L-BFGS-B', options=dict(maxiter=500)).x
    sgn = np.zeros(nc)
    for c_, i_ in zip(d.c, range(len(d.c))):
        if c_ >= 0: sgn[c_] = d.s[i_]
    best = None
    for x0_ in (0.3 * sgn, np.full(nc, 0.3)):
        r = minimize(m1_nll, x0_, args=(d, gw), jac=True, method='L-BFGS-B', options=dict(maxiter=500))
        if best is None or r.fun < best.fun: best = r
    return best.x
def m1_leg_lp(theta, d):  # (N,K) log P(hit | F_k) and log P(miss|F_k)
    lam, _ = m1_lam(theta, d.c); s1 = np.sqrt(1 - lam ** 2); z = (d.t[:, None] - lam[:, None] * XG[None, :]) / s1[:, None]
    return log_ndtr(z), log_ndtr(-z)
# ---------------- M1P (numeric gradient)
def m1p_parts(par, d, nc, leagues):
    lam = np.where(d.c >= 0, 0.7 * np.tanh(par[np.maximum(d.c, 0)]), 0.0)
    rho = np.array([0.7 * np.tanh(par[nc + leagues.index(l)]) if l in leagues else 0.0 for l in d.L.league.values]) if not hasattr(d, 'lgi') else np.where(d.lgi >= 0, 0.7 * np.tanh(par[nc + np.maximum(d.lgi, 0)]), 0.0)
    rho = np.where(d.c >= 0, rho, 0.0); s1 = np.sqrt(1 - lam ** 2 - rho ** 2)
    z = (d.t[:, None, None] - lam[:, None, None] * XG[None, :, None] - (d.s * rho)[:, None, None] * XP[None, None, :]) / s1[:, None, None]
    return z
def m1p_nll(par, d, nc, leagues):
    lam = np.where(d.c >= 0, 0.7 * np.tanh(par[np.maximum(d.c, 0)]), 0.0)
    rr = np.where((d.lgi >= 0) & (d.c >= 0), 0.7 * np.tanh(par[nc + np.maximum(d.lgi, 0)]), 0.0); sr = d.s * rr
    s1 = np.sqrt(1 - lam ** 2 - rr ** 2)
    z = (d.t[:, None, None] - lam[:, None, None] * XG[None, :, None] - sr[:, None, None] * XP[None, None, :]) / s1[:, None, None]
    sg = np.where(d.y == 1, 1.0, -1.0)[:, None, None]; u = sg * z; lp = log_ndtr(u)
    Spj = np.add.reduceat(lp, d.pstarts, axis=0) + LWP[None, None, :]; Sp = logsumexp(Spj, axis=2)
    Sg = np.add.reduceat(Sp, d.gpstarts, axis=0) + LWG; llg = logsumexp(Sg, axis=1)
    pig = np.exp(Sg - llg[:, None]); pij = np.exp(Spj - Sp[:, :, None])  # game x K ; player x K x J
    pidx = np.repeat(np.arange(len(d.pstarts)), np.diff(np.r_[d.pstarts, len(d.y)]))
    W = pig[d.g][:, :, None] * pij[pidx]  # N x K x J
    mills = np.exp(-0.5 * u ** 2 - 0.5 * math.log(2 * math.pi) - lp) * sg
    dzl = -XG[None, :, None] / s1[:, None, None] + z * (lam / s1 ** 2)[:, None, None]
    dzr = -(d.s[:, None, None] * XP[None, None, :]) / s1[:, None, None] + z * (rr / s1 ** 2)[:, None, None]
    gl = (W * mills * dzl).sum((1, 2)) * 0.7 * (1 - (lam / 0.7) ** 2); gr = (W * mills * dzr).sum((1, 2)) * 0.7 * (1 - (rr / 0.7) ** 2)
    grad = np.zeros_like(par); m = d.c >= 0
    grad[:nc] = np.bincount(d.c[m], weights=gl[m], minlength=nc); m2 = m & (d.lgi >= 0)
    grad[nc:] = np.bincount(d.lgi[m2], weights=gr[m2], minlength=len(par) - nc)
    return -llg.sum() + 0.5 * (par ** 2).sum(), -grad + par
def fit_m1p(d, nc, leagues, x0):
    d.lgi = np.array([leagues.index(l) if l in leagues else -1 for l in d.L.league.values])
    r = minimize(m1p_nll, x0, args=(d, nc, leagues), jac=True, method='L-BFGS-B', options=dict(maxiter=300)); return r.x
def m1p_game_ll(par, d, nc, leagues):
    d.lgi = np.array([leagues.index(l) if l in leagues else -1 for l in d.L.league.values])
    z = m1p_parts(par, d, nc, leagues); lp = log_ndtr(np.where(d.y[:, None, None] == 1, z, -z))
    Sp = logsumexp(np.add.reduceat(lp, d.pstarts, axis=0) + LWP[None, None, :], axis=2); Sg = np.add.reduceat(Sp, d.gpstarts, axis=0) + LWG
    return logsumexp(Sg, axis=1)
# ---------------- M2 (two factors, numeric gradient)
def m2_z(par, d, nc):
    a = np.where(d.c >= 0, 0.7 * np.tanh(par[np.maximum(d.c, 0)]), 0.0); b = np.where(d.c >= 0, 0.7 * np.tanh(par[nc + np.maximum(d.c, 0)]), 0.0) * d.h
    s1 = np.sqrt(1 - a ** 2 - b ** 2); return (d.t[:, None] - a[:, None] * F1g[None, :] - b[:, None] * F2g[None, :]) / s1[:, None]
def m2_game_ll(par, d, nc):
    z = m2_z(par, d, nc); lp = log_ndtr(np.where(d.y[:, None] == 1, z, -z)); return logsumexp(np.add.reduceat(lp, d.starts, axis=0) + LW22, axis=1)
def m2_nll(par, d, nc):
    a = np.where(d.c >= 0, 0.7 * np.tanh(par[np.maximum(d.c, 0)]), 0.0); bb = np.where(d.c >= 0, 0.7 * np.tanh(par[nc + np.maximum(d.c, 0)]), 0.0); b = bb * d.h
    s1 = np.sqrt(1 - a ** 2 - b ** 2); z = (d.t[:, None] - a[:, None] * F1g[None, :] - b[:, None] * F2g[None, :]) / s1[:, None]
    sg = np.where(d.y == 1, 1.0, -1.0)[:, None]; u = sg * z; lp = log_ndtr(u)
    S = np.add.reduceat(lp, d.starts, axis=0) + LW22; llg = logsumexp(S, axis=1); post = np.exp(S - llg[:, None])
    mills = np.exp(-0.5 * u ** 2 - 0.5 * math.log(2 * math.pi) - lp) * sg * post[d.g]
    dza = -F1g[None, :] / s1[:, None] + z * (a / s1 ** 2)[:, None]; dzb = (-F2g[None, :] / s1[:, None] + z * (b / s1 ** 2)[:, None]) * d.h[:, None]
    ga = (mills * dza).sum(1) * 0.7 * (1 - (a / 0.7) ** 2); gb = (mills * dzb).sum(1) * 0.7 * (1 - (bb / 0.7) ** 2)
    m = d.c >= 0; grad = np.r_[np.bincount(d.c[m], weights=ga[m], minlength=nc), np.bincount(d.c[m], weights=gb[m], minlength=nc)]
    return -llg.sum() + 0.5 * (par ** 2).sum(), -grad + par
def fit_m2(d, nc, x0):
    r = minimize(m2_nll, x0, args=(d, nc), jac=True, method='L-BFGS-B', options=dict(maxiter=300)); return r.x
# ---------------- pairwise lifts (Exp 132 style) on train one-per-root
def rel_of(tok_i, tok_j, h_i, h_j):
    if tok_i == tok_j: return 'sameplayer'
    if h_i != 0 and h_j != 0: return 'sameteam' if h_i == h_j else 'oppteam'
    return 'na'
def pair_lifts(d):
    acc = {}
    for gi in range(len(d.starts)):
        a = d.starts[gi]; b = d.starts[gi + 1] if gi + 1 < len(d.starts) else len(d.y)
        if b - a < 2: continue
        i, j = np.triu_indices(b - a, 1); i += a; j += a
        sc = np.where(d.s[i] + d.s[j] == 2, 'YY', np.where(d.s[i] + d.s[j] == -2, 'NN', 'YN'))
        tk = d.L.tok.values; lg = d.L.league.values[a]
        for ii, jj, s_ in zip(i, j, sc):
            k = (lg, s_, rel_of(tk[ii], tk[jj], d.h[ii], d.h[jj])); o = acc.setdefault(k, [0.0, 0.0, 0])
            o[0] += d.y[ii] * d.y[jj]; o[1] += d.p[ii] * d.p[jj]; o[2] += 1
    return {k: (v[0] / v[1] if v[2] >= 300 else 1.0) for k, v in acc.items()}, {('|'.join(k)): dict(L=round(v[0] / v[1], 4), n_pairs=v[2]) for k, v in acc.items()}
def pair_logq(idx, d, LIFT, lg_arr=None, tok=None):
    p = d.p[idx]; lq = np.log(p).sum()
    tk = d.L.tok.values if tok is None else tok; lgv = d.L.league.values if lg_arr is None else lg_arr
    for a_, b_ in itertools.combinations(idx, 2):
        if d.g[a_] != d.g[b_] or d.c[a_] < 0 or d.c[b_] < 0: continue
        s_ = 'YY' if d.s[a_] + d.s[b_] == 2 else 'NN' if d.s[a_] + d.s[b_] == -2 else 'YN'
        lq += math.log(LIFT.get((lgv[a_], s_, rel_of(tk[a_], tk[b_], d.h[a_], d.h[b_])), 1.0))
    return min(lq, math.log(p.min()))
# ---------------------------------------------------------------- helpers
def boot_ci(vals_by_cluster, B=2000, seed=144):
    v = np.asarray(vals_by_cluster, float); r = np.random.default_rng(seed); pk = r.integers(0, len(v), (B, len(v))); m = v[pk].mean(1)
    return round(float(v.mean()), 5), [round(float(x), 5) for x in np.percentile(m, [2.5, 97.5])], round(float((m <= 0).mean()), 4)
def ll_bin(lq, y):  # log loss of event with log prob lq
    q = min(max(math.exp(lq), 1e-12), 1 - 1e-12); return -(y * math.log(q) + (1 - y) * math.log(1 - q)), (q - y) ** 2
# ---------------------------------------------------------------- split runner
def run_split(name, train_days, test_days, lo, hi, seed=144):
    res = dict(train=[min(train_days), max(train_days)], test=[min(test_days), max(test_days)], ask=[lo, hi])
    Ltr_all = K0[K0.day.isin(train_days) & (K0.ask >= lo) & (K0.ask <= hi)]; Lte_all = K0[K0.day.isin(test_days) & (K0.ask >= lo) & (K0.ask <= hi)]
    hc, hpool = hcells(Ltr_all); cells = sorted(Ltr_all.cell.unique()); ci = {c: i for i, c in enumerate(cells)}; nc = len(cells); leagues = sorted(Ltr_all.league.unique())
    dtr = design(one_per_root(Ltr_all, seed), ci, hc, hpool); dte = design(one_per_root(Lte_all, seed + 1), ci, hc, hpool)
    res['n_train_legs'] = len(dtr.y); res['n_train_games'] = len(dtr.starts); res['n_test_legs'] = len(dte.y); res['n_test_games'] = len(dte.starts); res['n_test_nights'] = int(len(set(dte.night)))
    res['test_calibration_sum_y_minus_sum_p'] = round(float(dte.y.sum() - dte.p.sum()), 1)
    th1 = fit_m1(dtr, nc); res['M1_loadings'] = {c: round(float(0.9 * np.tanh(th1[i])), 4) for c, i in ci.items()}; log(name, 'M1 fit')
    par_p = fit_m1p(dtr, nc, leagues, np.r_[np.arctanh(np.clip(0.9 * np.tanh(th1) / 0.7, -0.95, 0.95)), np.full(len(leagues), 0.3)]); log(name, 'M1P fit')
    res['M1P_loadings'] = {c: round(float(0.7 * np.tanh(par_p[i])), 4) for c, i in ci.items()}; res['M1P_player_rho'] = {l: round(float(0.7 * np.tanh(par_p[nc + k])), 4) for k, l in enumerate(leagues)}
    sg_c = np.zeros(nc); sg_c[dtr.c[dtr.c >= 0]] = dtr.s[dtr.c >= 0]
    par2 = fit_m2(dtr, nc, np.r_[np.arctanh(np.clip(0.9 * np.tanh(th1) / 0.7, -0.95, 0.95)), 0.2 * sg_c]); log(name, 'M2 fit')
    res['M2_pace'] = {c: round(float(0.7 * np.tanh(par2[i])), 4) for c, i in ci.items()}; res['M2_margin'] = {c: round(float(0.7 * np.tanh(par2[nc + i])), 4) for c, i in ci.items()}
    LIFT, liftrep = pair_lifts(dtr); res['PAIR_lifts_train'] = liftrep
    # E1 per-game held-out LL
    lph, lpm = m1_leg_lp(th1, dte); y = dte.y[:, None] == 1; lpl = np.where(y, lph, lpm)
    ll_m1 = logsumexp(np.add.reduceat(lpl, dte.starts, axis=0) + LWG, axis=1)
    ll_ind = np.add.reduceat(np.where(dte.y == 1, np.log(dte.p), np.log(1 - dte.p)), dte.starts)
    ll_m1p = m1p_game_ll(par_p, dte, nc, leagues); ll_m2 = m2_game_ll(par2, dte, nc)
    gn = dte.night[dte.starts]; E1 = {}
    for mn, llm in (('M1', ll_m1), ('M1P', ll_m1p), ('M2', ll_m2)):
        dlt = llm - ll_ind; m_, ci_, p_ = boot_ci(dlt); row = dict(delta_LL_per_game_model_minus_IND=m_, ci95_game=ci_, p_one_sided_le0=p_, total_delta=round(float(dlt.sum()), 3), per_leg=round(float(dlt.sum() / len(dte.y)), 5))
        if len(set(gn)) >= 5:
            byn = pd.Series(dlt).groupby(gn).sum(); nm, nci, npv = boot_ci(byn.values); row.update(per_night_mean=nm, ci95_night=nci, p_night=npv)
        E1[mn] = row; CELLS.append((f'{name}|E1|{mn}', p_, ci_[0] > 0))
    res['E1_heldout_game_LL'] = E1; log(name, 'E1 done')
    # E2 blocks
    rng = np.random.default_rng(seed + 7); ms = (2, 3, 4, 6, 8, 12); NB = 60 if QUICK else 200
    d_ = dte; d_.lgi = np.array([leagues.index(l) if l in leagues else -1 for l in d_.L.league.values])
    zP = m1p_parts(par_p, d_, nc, leagues); lpPh = log_ndtr(zP); lpPm = log_ndtr(-zP); z2 = m2_z(par2, d_, nc); lp2h = log_ndtr(z2)
    lpP_marg_h = logsumexp(lpPh + LWP[None, None, :], axis=2)  # (N,K) player-factor integrated, valid for distinct players
    E2 = {}
    for setname in ('A_distinct_players', 'B_distinct_roots'):
        for m in ms:
            per = {k: [] for k in ('IND', 'PAIR', 'M1', 'M1P', 'M2')}; brier = {k: [] for k in per}; gnight = []; ys = []
            for gi in range(len(d_.starts)):
                a = d_.starts[gi]; b = d_.starts[gi + 1] if gi + 1 < len(d_.starts) else len(d_.y); idx_all = np.arange(a, b)
                toks = d_.L.tok.values[a:b]
                if setname.startswith('A') and len(set(toks)) < m: continue
                if setname.startswith('B') and len(idx_all) < m: continue
                acc = {k: [0.0, 0.0] for k in per}
                for _ in range(NB):
                    if setname.startswith('A'):
                        utok = rng.choice(np.unique(toks), m, replace=False); idx = np.array([rng.choice(idx_all[toks == t_]) for t_ in utok])
                    else: idx = rng.choice(idx_all, m, replace=False)
                    yb = float(d_.y[idx].all()); ys.append(yb)
                    lqs = dict(IND=float(np.log(d_.p[idx]).sum()), PAIR=pair_logq(idx, d_, LIFT), M1=float(logsumexp(lph[idx].sum(0) + LWG)),
                               M2=float(logsumexp(lp2h[idx].sum(0) + LW22)))
                    if setname.startswith('A'): lqs['M1P'] = float(logsumexp(lpP_marg_h[idx].sum(0) + LWG))
                    else:
                        idx_s = idx[np.argsort(d_.pl[idx])]; plv = d_.pl[idx_s]; st = np.r_[0, np.flatnonzero(np.diff(plv)) + 1]
                        Sp = logsumexp(np.add.reduceat(lpPh[idx_s], st, axis=0) + LWP[None, None, :], axis=2); lqs['M1P'] = float(logsumexp(Sp.sum(0) + LWG))
                    for k, lq in lqs.items(): l_, b_ = ll_bin(lq, yb); acc[k][0] += l_ / NB; acc[k][1] += b_ / NB
                for k in per: per[k].append(acc[k][0]); brier[k].append(acc[k][1])
                gnight.append(d_.night[a])
            if len(per['IND']) < 8: continue
            row = dict(n_games=len(per['IND']), n_blocks=len(ys), all_hit_rate=round(float(np.mean(ys)), 4), logloss={k: round(float(np.mean(v)), 5) for k, v in per.items()}, brier={k: round(float(np.mean(v)), 5) for k, v in brier.items()})
            for k in ('PAIR', 'M1', 'M1P', 'M2'):
                dl = np.array(per['IND']) - np.array(per[k])  # >0 = model better
                m_, ci_, p_ = boot_ci(dl); row[f'{k}_gain_vs_IND_logloss'] = dict(mean=m_, ci95_game=ci_, p_one_sided_le0=p_)
                if len(set(gnight)) >= 5:
                    byn = pd.Series(dl).groupby(gnight).mean(); nm, nci, npv = boot_ci(byn.values); row[f'{k}_gain_vs_IND_logloss'].update(night_mean=nm, ci95_night=nci)
                CELLS.append((f'{name}|E2|{setname}|m{m}|{k}', p_, ci_[0] > 0))
            dl = np.array(per['PAIR']) - np.array(per['M1']); m_, ci_, p_ = boot_ci(dl); row['M1_gain_vs_PAIR_logloss'] = dict(mean=m_, ci95_game=ci_, p_one_sided_le0=p_); CELLS.append((f'{name}|E2|{setname}|m{m}|M1vsPAIR', p_, ci_[0] > 0))
            E2[f'{setname}|m={m}'] = row
    res['E2_heldout_blocks'] = E2; log(name, 'E2 done')
    return res, dict(th1=th1, par_p=par_p, par2=par2, ci=ci, nc=nc, leagues=leagues, hc=hc, hpool=hpool, LIFT=LIFT)
SPLITS = [('S1_R1', 'nov06_27', 'nov28_29', 0.50, 0.94), ('S2_R1', 'nov06_19', 'nov20_29', 0.50, 0.94), ('S1_R2', 'nov06_27', 'nov28_29', 0.70, 0.97), ('S2_R2', 'nov06_19', 'nov20_29', 0.70, 0.97)]
days = OUT['k_legs_days']
def dr(lbl): a, b = lbl.split('_'); a = '2026-11-' + a[3:]; b = '2026-11-' + b; return [d for d in days if a <= d <= b]
SPL = {}; FITS = {}
for name, tr, te, lo, hi in (SPLITS[:1] if QUICK else SPLITS):
    SPL[name], FITS[name] = run_split(name, dr(tr), dr(te), lo, hi)
OUT['splits'] = SPL
# ---------------------------------------------------------------- tickets
SER = {'KXNBAPTS': 'player_points', 'KXNBA3PT': 'player_threes', 'KXNBAREB': 'player_rebounds', 'KXNBAAST': 'player_assists', 'KXNBAPRA': 'player_points_rebounds_assists', 'KXNHLPTS': 'player_points',
       'KXNFLRECYDS': 'player_reception_yds', 'KXNFLREC': 'player_receptions', 'KXNFLRSHYDS': 'player_rush_yds', 'KXNFLPASSYDS': 'player_pass_yds'}
def ticket_frame():
    T = pd.DataFrame(json.load(open(os.path.join(H, 'exp73_idea107_legs.json'))))[['ticket', 'night', 'leg', 'side', 'y', 'a']]; T['src'] = 'exp73'
    rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')) if l.strip()]
    res = json.load(open(os.path.join(H, 'exp152_data/dec02_leg_results.json')))['markets']; D2 = []; seen = set()
    for r in rows:
        if r.get('source') == 'dec02_hp_forced' and r.get('placed') and isinstance(r.get('legs'), list):
            key = tuple(sorted((z['ticker'], z['side']) for z in r['legs']))
            if key in seen: continue  # Cb filled 3x: copies 2 and 3 have identical legs (counted once); copy 1 differs by 2 legs (kept as its own ticket)
            seen.add(key)
            for z in r['legs']:
                rr = res.get(z['ticker'], {}).get('result')
                # ask_at_place / bid_at_place are YES-side quotes even on NO legs (checked: 127/131 NO legs have 1-bid_at_place within 1c of the NO live_ask)
                a_ = z.get('ask_at_place') if z['side'] == 'yes' else (1 - z['bid_at_place'] if z.get('bid_at_place') is not None else z.get('live_ask'))
                D2.append(dict(ticket='DEC02_' + r['tag'] + '_' + r['ticker'][-9:], night='2026-12-02', leg=z['ticker'], side=z['side'], y=(1.0 if rr == z['side'] else 0.0) if rr in ('yes', 'no') else np.nan, a=a_, src='dec02'))
    T = pd.concat([T, pd.DataFrame(D2)], ignore_index=True)
    seg = T.leg.str.split('-'); T['ser'] = seg.str[0]; T['gk'] = seg.str[1]; T['evc'] = T.gk.str[7:]; T['tok'] = seg.str[2].fillna(''); T['root'] = T.leg.str.rsplit('-', n=1).str[0]
    T['league'] = T.leg.str.extract(r'^KX(NBA|NHL|NFL)')[0].str.lower(); T['family'] = T.ser.map(SER); T['isprop'] = T.family.notna() & T.league.notna()
    T['cell'] = np.where(T.isprop, T.league.fillna('') + '|' + T.family.fillna('') + '|' + T.side, 'unmodelled'); T['game'] = T.gk; T['day'] = T.night
    T['home'] = 0.0
    for t, x in T.groupby('ticket'):
        T.loc[x.index, 'home'] = add_home(x, 'gk', 'evc', 'tok', x.isprop)
    return T
TK = ticket_frame()
OUT['ticket_inputs'] = dict(exp73_tickets=int(TK[TK.src == 'exp73'].ticket.nunique()), dec02_distinct_tickets=int(TK[TK.src == 'dec02'].ticket.nunique()),
                            dec02_legs=int((TK.src == 'dec02').sum()), dec02_legs_void_or_unsettled_dropped=int(TK[(TK.src == 'dec02')].y.isna().sum()))
def collapse(x):
    # same root + same side -> tightest rung (lowest ask); y = all of them hit
    out = []
    for (r_, s_), z in x.groupby(['root', 'side'], sort=False):
        if len(z) == 1 or not z.isprop.iat[0]: out.extend(z.to_dict('records')); continue
        rec = z.loc[z.a.idxmin()].to_dict(); rec['y'] = float(z.y.min()); out.append(rec)
    return pd.DataFrame(out)
def ticket_design(x, fit):
    x = x[x.y.notna() & x.a.notna()]
    if len(x) == 0: return None
    x = collapse(x).copy(); x['y'] = x.y.astype(float)
    hc = dict(fit['hc']); d = design(x.assign(ask=x.a.astype(float)), fit['ci'], hc, fit['hpool'])
    unm = d.c < 0; d.p[unm] = np.clip(d.L.a.values[unm] * HPOOL, 0.02, 0.995); d.t = ndtri(d.p); return d
def ticket_scores(d, fit):
    nc, leagues = fit['nc'], fit['leagues']; y = d.y
    out = dict(n=len(y), hits=int(y.sum()), allhit=int(y.all()))
    lph, lpm = m1_leg_lp(fit['th1'], d)
    out['lq'] = dict(IND=float(np.log(d.p).sum()), M1=float(logsumexp(np.add.reduceat(lph, d.starts, axis=0) + LWG, axis=1).sum()),
                     PAIR=float(sum(pair_logq(np.arange(a, (d.starts[i + 1] if i + 1 < len(d.starts) else len(y))), d, fit['LIFT']) for i, a in enumerate(d.starts))))
    if fit.get('par_p') is not None:
        d.lgi = np.array([leagues.index(l) if l in leagues else -1 for l in d.L.league.fillna('').values]); z = m1p_parts(fit['par_p'], d, nc, leagues)
        Sp = logsumexp(np.add.reduceat(log_ndtr(z), d.pstarts, axis=0) + LWP[None, None, :], axis=2); out['lq']['M1P'] = float(logsumexp(np.add.reduceat(Sp, d.gpstarts, axis=0) + LWG, axis=1).sum())
        out['fullLL'] = dict(IND=float(np.where(y == 1, np.log(d.p), np.log(1 - d.p)).sum()), M1=float(logsumexp(np.add.reduceat(np.where(y[:, None] == 1, lph, lpm), d.starts, axis=0) + LWG, axis=1).sum()),
                             M1P=float(m1p_game_ll(fit['par_p'], d, nc, leagues).sum()))
    else:
        out['fullLL'] = dict(IND=float(np.where(y == 1, np.log(d.p), np.log(1 - d.p)).sum()), M1=float(logsumexp(np.add.reduceat(np.where(y[:, None] == 1, lph, lpm), d.starts, axis=0) + LWG, axis=1).sum()))
    # variance of hit count under M1 (for D): Var = sum p(1-p) + 2 sum_{same game pairs} (P_ij - p_i p_j)
    ph = np.exp(lph); cov = 0.0
    for i, a in enumerate(d.starts):
        b = d.starts[i + 1] if i + 1 < len(d.starts) else len(y)
        if b - a < 2: continue
        P = ph[a:b]; W = np.exp(LWG); Pij = (P[:, None, :] * P[None, :, :] * W).sum(2); pi = d.p[a:b]
        iu = np.triu_indices(b - a, 1); cov += float((Pij[iu] - np.outer(pi, pi)[iu]).sum())
    out['E'] = float(d.p.sum()); out['V_ind'] = float((d.p * (1 - d.p)).sum()); out['V_M1'] = out['V_ind'] + 2 * cov
    return out
def fit_on(days_, lo=0.50, hi=0.94, full=True, seed=144):
    L = K0[K0.day.isin(days_) & (K0.ask >= lo) & (K0.ask <= hi)]; hc, hpool = hcells(L); cells = sorted(L.cell.unique()); ci = {c: i for i, c in enumerate(cells)}; nc = len(cells); leagues = sorted(L.league.unique())
    d = design(one_per_root(L, seed), ci, hc, hpool); th1 = fit_m1(d, nc); LIFT, _ = pair_lifts(d); par_p = None
    if full: par_p = fit_m1p(d, nc, leagues, np.r_[np.arctanh(np.clip(0.9 * np.tanh(th1) / 0.7, -0.95, 0.95)), np.full(len(leagues), 0.3)])
    return dict(th1=th1, par_p=par_p, ci=ci, nc=nc, leagues=leagues, hc=hc, hpool=hpool, LIFT=LIFT, d=d)
# held-out tickets: night >= Nov 28.  Nov 28-30 -> fit on Nov 6-27 (== S1 fit); Dec 2 -> fit on all k_legs (Nov 6-29)
FIT_S1 = FITS.get('S1_R1'); FIT_ALL = fit_on(days, full=True); log('fit_all done')
TS = {}
for t, x in TK.groupby('ticket'):
    night = x.night.iat[0]
    if night >= '2026-11-28':
        fit = FIT_ALL if night >= '2026-11-30' and night > days[-1] else FIT_S1
        if night in ('2026-11-28', '2026-11-29'): fit = FIT_S1
        d = ticket_design(x, fit)
        if d is None: continue
        sc = ticket_scores(d, fit); sc['night'] = night; sc['fit'] = 'nov06_27' if fit is FIT_S1 else 'nov06_29'; TS[t] = sc
# walk-forward Exp 73 tickets Nov 10..27 (M1 + PAIR, refit per night on k_legs days < night)
WF = {}
for night in sorted({n for n in TK[TK.src == 'exp73'].night if '2026-11-10' <= n <= '2026-11-27'}):
    tr = [d_ for d_ in days if d_ < night]
    if len(tr) < 3: continue
    fit = fit_on(tr, full=False)
    for t, x in TK[(TK.night == night)].groupby('ticket'):
        d = ticket_design(x, fit)
        if d is not None: sc = ticket_scores(d, fit); sc['night'] = night; sc['fit'] = f'days<{night}'; WF[t] = sc
log('tickets scored', len(TS), len(WF))
def summarize_tickets(S, models):
    if not S: return None
    ks = list(S); r = dict(n_tickets=len(ks), n_nights=len({S[k]['night'] for k in ks}), legs_total=int(sum(S[k]['n'] for k in ks)), all_hit_obs=int(sum(S[k]['allhit'] for k in ks)))
    for mdl in models:
        r[f'exp_all_hit_{mdl}'] = round(float(sum(math.exp(S[k]['lq'][mdl]) for k in ks)), 4)
        r[f'allhit_logscore_{mdl}'] = round(float(sum(ll_bin(S[k]['lq'][mdl], S[k]['allhit'])[0] for k in ks)), 5)
    for mdl in models:
        if mdl == 'IND': continue
        dl = np.array([ll_bin(S[k]['lq']['IND'], S[k]['allhit'])[0] - ll_bin(S[k]['lq'][mdl], S[k]['allhit'])[0] for k in ks])
        bn = pd.Series(dl).groupby([S[k]['night'] for k in ks]).sum().values; m_, ci_, p_ = boot_ci(bn)
        r[f'allhit_logscore_gain_{mdl}_vs_IND'] = dict(total=round(float(dl.sum()), 5), per_night_mean=m_, ci95_night=ci_, p_one_sided_le0=p_)
    for mdl in [m for m in models if m in ('M1', 'M1P')]:
        dl = np.array([S[k]['fullLL'].get(mdl, np.nan) - S[k]['fullLL']['IND'] for k in ks])
        if np.isnan(dl).any(): continue
        bn = pd.Series(dl).groupby([S[k]['night'] for k in ks]).sum().values; m_, ci_, p_ = boot_ci(bn)
        r[f'fullLL_gain_{mdl}_vs_IND'] = dict(total=round(float(dl.sum()), 4), per_night_mean=m_, ci95_night=ci_, p_one_sided_le0=p_)
    Hh = np.array([S[k]['hits'] for k in ks]); E = np.array([S[k]['E'] for k in ks]); Vi = np.array([S[k]['V_ind'] for k in ks]); Vm = np.array([S[k]['V_M1'] for k in ks])
    r['D_obs_vs_IND'] = round(float(((Hh - E) ** 2).sum() / Vi.sum()), 3); r['D_pred_M1'] = round(float(Vm.sum() / Vi.sum()), 3); r['hits_obs'] = int(Hh.sum()); r['hits_exp'] = round(float(E.sum()), 1)
    return r
OUT['T_heldout_tickets_night_ge_nov28'] = dict(all=summarize_tickets(TS, ('IND', 'PAIR', 'M1', 'M1P')),
                                               legs_ge_15=summarize_tickets({k: v for k, v in TS.items() if v['n'] >= 15}, ('IND', 'PAIR', 'M1', 'M1P')),
                                               dec02_only=summarize_tickets({k: v for k, v in TS.items() if k.startswith('DEC02')}, ('IND', 'PAIR', 'M1', 'M1P')),
                                               per_ticket={k: dict(night=v['night'], n=v['n'], hits=v['hits'], allhit=v['allhit'], q={m: float(f"{math.exp(q):.4g}") for m, q in v['lq'].items()}, fullLL_minus_IND={m: round(v['fullLL'][m] - v['fullLL']['IND'], 3) for m in v['fullLL']}) for k, v in TS.items()})
OUT['T_walkforward_exp73_nov10_27'] = summarize_tickets(WF, ('IND', 'PAIR', 'M1'))
for lab, blk in (('T_heldout_all', OUT['T_heldout_tickets_night_ge_nov28']['all']), ('T_walkforward', OUT['T_walkforward_exp73_nov10_27'])):
    if not blk: continue
    for k, v in blk.items():
        if isinstance(v, dict) and 'p_one_sided_le0' in v: CELLS.append((f'{lab}|{k}', v['p_one_sided_le0'], v['ci95_night'][0] > 0))
# ---------------------------------------------------------------- CI width at 35-50 legs (M1 parameter bootstrap, B=100 game-resampled refits on all k_legs)
Bb = 20 if QUICK else 100; dall = FIT_ALL['d']; G = len(dall.starts); rng = np.random.default_rng(1440); TH = []
for b in range(Bb):
    gw = np.bincount(rng.integers(0, G, G), minlength=G).astype(float); TH.append(fit_m1(dall, FIT_ALL['nc'], gw=gw, x0=FIT_ALL['th1']))
log('bootstrap refits done')
shapes = {}
for t, x in TK.groupby('ticket'):
    x2 = x.copy(); x2['y'] = x2.y.fillna(0.0); d = ticket_design(x2, FIT_ALL)
    if d is None: continue
    n = len(d.y)
    if not (15 <= n <= 60): continue
    lr = []
    for th in TH:
        lph, _ = m1_leg_lp(th, d); lr.append(float(logsumexp(np.add.reduceat(lph, d.starts, axis=0) + LWG, axis=1).sum() - np.log(d.p).sum()))
    lph, _ = m1_leg_lp(FIT_ALL['th1'], d); pt = float(logsumexp(np.add.reduceat(lph, d.starts, axis=0) + LWG, axis=1).sum() - np.log(d.p).sum())
    shapes[t] = dict(n=n, point=pt, draws=np.array(lr))
def bucket(n): return '15-17' if n <= 17 else '18-24' if n <= 24 else '25-34' if n <= 34 else '35-50' if n <= 50 else '51-60'
CIW = {}
for bk in ('15-17', '18-24', '25-34', '35-50', '51-60'):
    ks = [k for k, v in shapes.items() if bucket(v['n']) == bk]
    if not ks: continue
    M = np.array([shapes[k]['draws'] for k in ks]); dm = np.exp(M.mean(0)); lo_, hi_ = np.percentile(dm, [2.5, 97.5])
    per = [(k, float(np.exp(shapes[k]['point'])), [float(np.exp(np.percentile(shapes[k]['draws'], 2.5))), float(np.exp(np.percentile(shapes[k]['draws'], 97.5)))]) for k in ks]
    CIW[bk] = dict(n_tickets=len(ks), ratio_M1_over_IND_point_mean=round(float(np.exp(np.mean([shapes[k]['point'] for k in ks]))), 4), ci95=[round(float(lo_), 4), round(float(hi_), 4)], ci_hi_over_lo=round(float(hi_ / lo_), 4),
                   max_per_ticket_hi_over_lo=round(max(c[1] / c[0] for _, _, c in per), 4), per_ticket={k: dict(ratio=round(r_, 4), ci95=[round(c[0], 4), round(c[1], 4)]) for k, r_, c in per})
OUT['CI_width_M1_over_IND_by_leg_bucket'] = CIW; OUT['exp132_pairwise_35_50_reference'] = dict(ratio_mean=2.692, ci95=[0.101, 74.599])
OUT['M1_loadings_all_days'] = {c: round(float(0.9 * np.tanh(FIT_ALL['th1'][i])), 4) for c, i in FIT_ALL['ci'].items()}
OUT['M1P_all_days'] = {'loadings': {c: round(float(0.7 * np.tanh(FIT_ALL['par_p'][i])), 4) for c, i in FIT_ALL['ci'].items()}, 'rho': {l: round(float(0.7 * np.tanh(FIT_ALL['par_p'][FIT_ALL['nc'] + k])), 4) for k, l in enumerate(FIT_ALL['leagues'])}}
# ---------------------------------------------------------------- cells / correction
pv = np.array([c[1] for c in CELLS]); OUT['cells_tried'] = len(CELLS); OUT['cells_ci_lower_gt0'] = [c[0] for c in CELLS if c[2]]
OUT['min_p'] = float(pv.min()) if len(pv) else None; OUT['bonferroni_min_p_within_exp'] = float(min(1.0, pv.min() * len(pv))) if len(pv) else None
OUT['cells'] = [dict(cell=c[0], p=c[1], ci_lower_gt0=bool(c[2])) for c in CELLS]; OUT['runtime_s'] = round(time.time() - T0, 1)
json.dump(OUT, open(os.path.join(H, 'exp152_idea176_results.json' if not QUICK else 'exp152_idea176_results_quick.json'), 'w'), indent=1, default=str)
log('done; cells', len(CELLS))
