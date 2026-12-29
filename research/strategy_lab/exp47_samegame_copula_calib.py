#!/usr/bin/env python3
"""Exp 47: same-game dependence (one-factor Gaussian copula) + ask-calibration equation for NBA/NHL props. PAPER / READ-ONLY.
Data: Exp 43 cache (exp43_cache/snapshots.json + mk_*.json): settled Nov 6-30 2026 NBA/NHL prop markets, snapshot quote = hourly candle
ending in [S-3h, S-2h] (S = ESPN start), open before S-2h, valid 0<bid<=ask<1; YES ask = yes_ask, NO ask = 1 - yes_bid. Binary results only.
Network: only public unauthenticated GET /markets/{ticker} for the A14/BIG44 legs (read-only outcome check). Receipts read only via
exp41_idea58_results.json (already-extracted legs). Nothing in data/real_bets or real_kalshi_combos.jsonl is touched.

ALL DATA ARE 2026-27 (no earlier Kalshi prop asks on disk) -> TEMPORAL SPLIT, EXPLORATORY: TRAIN = event date 2026-11-06..11-19 (14 days),
TEST = 2026-11-20..11-30 (<=11 days -> IDEA-56 flag TOO SHORT on every test verdict). One declared look at TEST.

PREREG (written before any number below was computed):
 TASK A legs: per market take the favored side (YES if yes_ask >= 0.5 else NO) with its ask a; keep 0.60 <= a <= 0.99; then ONE rung per
   (game, player, series): the rung whose a is closest to 0.85 (ties -> lower strike ticker sort). Marginal q_i = a_i (ask) [primary];
   secondary marginal = Task B model B1 fitted on TRAIN.
 Model C (one-factor Gaussian copula / shared game factor): leg i hits iff sqrt(rho)*G + sqrt(1-rho)*e_i <= Phi^-1(q_i), G,e ~ N(0,1) iid.
   P(hit_i | G) = Phi((Phi^-1(q_i) - sqrt(rho) G)/sqrt(1-rho)). rho >= 0 fitted by maximum likelihood of each TRAIN game's full leg outcome
   vector (Gauss-Hermite, 60 nodes), grid 0..0.6 step 0.0025. CI: game bootstrap B=500, seed 4701, 2.5/97.5 pct.
   Model I: independence, rho = 0.
   Stability (descriptive): rho on TEST alone, by league (nba/nhl), by NBA series (legs of that series only, games with >= 2 such legs),
   by side (YES-only legs).
 OOS bundle test (TEST games only): for k = 2..10 and each test game with >= k legs, draw 30 random k-subsets (seed 4702). Outcome = all
   legs hit. P_I = prod q; P_C = integral prod P(hit|G). Scores: log loss and Brier (pooled over k and per k); difference I - C with
   game-cluster bootstrap B=2000 seed 4703, 95% CI (positive favours C). Calibration: logistic fit y ~ a + b*logit(P) pooled; report b
   (ideal 1) and mean predicted vs realized all-hit rate per k.
 OOS miss-count test (TEST games, all legs of the game): M = misses. Log score of the realized M under each model's PMF (Poisson-binomial
   conditional on G, integrated); sum (M-E)^2 / sum Var_pred (dispersion; ideal 1); Brier of P(M>=2).
 C "improves" bundle probabilities only if BOTH bundle LL and Brier differences have 95% CI > 0. Report only.
 A14/BIG44: legs read from exp41_idea58_results.json; outcomes fetched (public GET) where settled; joint probability under I vs C (rho from
   TRAIN, applied within each same-game group, groups independent) vs the outcome.
 TASK B (calibration): rows = all graded sides (YES and NO) with 0.50 <= a <= 0.99 (both tasks binary only).
   B0 raw ask. B1 logit(p) = a0 + b1*logit(ask). B2 = B1 + series dummies + NO-side dummy. Fit by ML on TRAIN (B2 ridge 1e-3 on dummies).
   TEST: Brier and LL of B1, B2 vs B0, difference with game-cluster bootstrap B=2000 seed 4704, 95% CI.
   Edge check: TEST sides with p_hat > a + 0.07a(1-a) (per model); fee-adjusted r = (y - a - fee)*100 with 95% CI and 90% LCB (10th pct),
   overall, by band [.50,.70) [.70,.75) [.75,.80) [.80,.85) [.85,.90) [.90,.99] and by series; "reported positive" only if LCB90 > 0 and
   n_days >= 14 (impossible on an 11-day TEST -> report-only). Also r for the 70-80% band of TEST (no selection) for reference.
"""
import os, json, sys, time, urllib.request, numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import minimize
import exp43_idea59_highask as E
H = os.path.dirname(os.path.abspath(__file__)); C = E.C
SPLIT = '2026-11-19'
GH_X, GH_W = np.polynomial.hermite_e.hermegauss(60); GH_W = GH_W / GH_W.sum()
def load():
    sn = json.load(open(os.path.join(C, 'snapshots.json'))); mk = {}
    for lg, ss in E.SERIES.items():
        for s in ss:
            for m in E.markets(s): mk[m['ticker']] = (lg, s, m)
    rows = []
    for t, v in sn['snaps'].items():
        lg, s, m = mk[t]; c = v['c']
        if not (v['T'] - 3600 <= c['ts'] <= v['T']) or c['bid'] is None or c['ask'] is None or m.get('result') not in ('yes', 'no'): continue
        bid, ask = float(c['bid']), float(c['ask'])
        if not (0 < bid <= ask < 1): continue
        d, _ = E.ev_date(m['event_ticker']); seg = t.split('-'); yv = 1.0 if m['result'] == 'yes' else 0.0
        rows.append(dict(lg=lg, series=s, ticker=t, player=seg[2] if len(seg) > 3 else '', day=str(d), gm=lg + ':' + m['event_ticker'].split('-')[1], bid=bid, ask=ask, yv=yv))
    return pd.DataFrame(rows)
def legs_A(M):
    fav_yes = M.ask >= 0.5
    L = M.assign(side=np.where(fav_yes, 'yes', 'no'), a=np.where(fav_yes, M.ask, (1 - M.bid).round(4)), y=np.where(fav_yes, M.yv, 1 - M.yv))
    L = L[(L.a >= 0.60) & (L.a <= 0.99)].copy(); L['dist'] = (L.a - 0.85).abs()
    return L.sort_values(['dist', 'ticker']).drop_duplicates(['gm', 'player', 'series']).drop(columns='dist').reset_index(drop=True)
def cond(q, rho):  # (n_legs, nodes)
    z = norm.ppf(np.clip(q, 1e-6, 1 - 1e-6))[:, None]; return norm.cdf((z - np.sqrt(rho) * GH_X[None, :]) / np.sqrt(1 - rho))
def game_ll(q, y, rho):
    p = cond(q, rho); l = np.where(y[:, None] == 1, p, 1 - p); return np.log(np.clip((np.exp(np.log(np.clip(l, 1e-300, 1)).sum(0)) * GH_W).sum(), 1e-300, None))
GRID = np.arange(0, 0.6001, 0.0025)
def fit_rho(groups):
    if not groups: return float('nan'), None
    ll = np.array([[game_ll(q, y, r) for r in GRID] for q, y in groups])  # games x grid
    return float(GRID[ll.sum(0).argmax()]), ll
def boot_rho(ll, B=500, seed=4701):
    rng = np.random.default_rng(seed); n = ll.shape[0]
    o = np.sort([GRID[ll[rng.integers(0, n, n)].sum(0).argmax()] for _ in range(B)]); return [round(float(np.percentile(o, 2.5)), 4), round(float(np.percentile(o, 97.5)), 4)]
def groups_of(L, qcol='a', min_legs=2):
    return [(g[qcol].values, g.y.values) for _, g in L.groupby('gm') if len(g) >= min_legs]
def logit(p): p = np.clip(p, 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
def fit_logit(X, y, ridge=None):
    def nll(w):
        z = X @ w; return np.sum(np.logaddexp(0, z) - y * z) + (0 if ridge is None else ridge * np.sum((w * (ridge_mask)) ** 2))
    ridge_mask = np.zeros(X.shape[1]); ridge_mask[2:] = 1
    return minimize(nll, np.r_[0, 1, np.zeros(X.shape[1] - 2)], method='L-BFGS-B').x
def clus_ci(vals, gm, B=2000, seed=0):
    d = pd.DataFrame(dict(v=vals, g=gm)).groupby('g').v.agg(['sum', 'count']); S, N = d['sum'].values, d['count'].values; rng = np.random.default_rng(seed)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(B)])
    return [round(float(S.sum() / N.sum()), 5), round(float(o[50]), 5), round(float(o[1949]), 5), round(float(o[200]), 5)]
def window(df):
    dd = pd.to_datetime(df.day); nd = int(dd.dt.date.nunique())
    return dict(date_min=str(dd.min().date()), date_max=str(dd.max().date()), n_days=nd, n_games=int(df.gm.nunique()), flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok')
def pb_pmf(p):  # Poisson-binomial PMF of misses given hit probs p
    f = np.zeros(len(p) + 1); f[0] = 1
    for pi in p: f[1:] = f[1:] * pi + f[:-1] * (1 - pi); f[0] *= pi
    return f
def miss_pmf(q, rho):
    P = cond(q, rho); return sum(w * pb_pmf(P[:, j]) for j, w in enumerate(GH_W))
def kalshi_result(t):
    try:
        m = json.load(urllib.request.urlopen(urllib.request.Request(f'{E.B}/markets/{t}', headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))['market']; time.sleep(0.3)
        return m.get('result') if m.get('result') in ('yes', 'no') else None
    except Exception: return None
def main():
    M = load(); OUT = {}
    # ---------- TASK B first (needed as secondary marginal) ----------
    S = []
    for side in ('yes', 'no'):
        a = M.ask if side == 'yes' else (1 - M.bid).round(4); y = M.yv if side == 'yes' else 1 - M.yv
        S.append(M.assign(side=side, a=a, y=y))
    S = pd.concat(S); S = S[(S.a >= 0.50) & (S.a <= 0.99)].reset_index(drop=True)
    series = sorted(S.series.unique())
    def X1(d): return np.c_[np.ones(len(d)), logit(d.a.values)]
    def X2(d): return np.c_[X1(d), np.array([(d.series == s).values for s in series[1:]]).T.astype(float), (d.side == 'no').values.astype(float)]
    tr, te = S[S.day <= SPLIT], S[S.day > SPLIT]
    w1 = fit_logit(X1(tr), tr.y.values); w2 = fit_logit(X2(tr), tr.y.values, ridge=1e-3)
    p1 = 1 / (1 + np.exp(-X1(te) @ w1)); p2 = 1 / (1 + np.exp(-X2(te) @ w2)); p0 = te.a.values; y = te.y.values
    br = lambda p: (p - y) ** 2; ll = lambda p: -(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))
    B = dict(train=window(tr) | dict(n=len(tr)), test=window(te) | dict(n=len(te)), w1=[round(float(x), 4) for x in w1],
             w2_head=[round(float(x), 4) for x in w2[:2]], w2_series={s: round(float(x), 4) for s, x in zip(series[1:], w2[2:-1])}, w2_no_side=round(float(w2[-1]), 4),
             brier=dict(ask=round(float(br(p0).mean()), 5), B1=round(float(br(p1).mean()), 5), B2=round(float(br(p2).mean()), 5)),
             logloss=dict(ask=round(float(ll(p0).mean()), 5), B1=round(float(ll(p1).mean()), 5), B2=round(float(ll(p2).mean()), 5)))
    for nm, p in (('B1', p1), ('B2', p2)):
        B[f'brier_ask_minus_{nm}'] = clus_ci(br(p0) - br(p), te.gm.values, seed=4704); B[f'll_ask_minus_{nm}'] = clus_ci(ll(p0) - ll(p), te.gm.values, seed=4704)
    te = te.assign(p1=p1, p2=p2, fee=0.07 * te.a * (1 - te.a)); te['r'] = (te.y - te.a - te.fee) * 100
    bands = [(0.5, .7), (.7, .75), (.75, .8), (.8, .85), (.85, .9), (.9, .9901)]
    def rcell(x):
        if len(x) < 2: return dict(n=len(x))
        c = clus_ci(x.r.values, x.gm.values, seed=4705); w = window(x)
        return dict(n=len(x), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), fee_adj_pts=round(c[0], 2), ci95=[round(c[1], 2), round(c[2], 2)],
                    lcb90=round(c[3], 2), **w, reported_positive=bool(c[3] > 0 and w['n_days'] >= 14))
    for nm in ('p1', 'p2'):
        sel = te[te[nm] > te.a + te.fee]
        B[f'edge_{nm}'] = dict(all=rcell(sel), by_band={f'{lo:.2f}-{hi:.2f}': rcell(sel[(sel.a >= lo) & (sel.a < hi)]) for lo, hi in bands},
                               by_series={s: rcell(sel[sel.series == s]) for s in series})
    B['test_7080_reference'] = rcell(te[(te.a >= .7) & (te.a < .8)])
    OUT['B'] = B
    # ---------- TASK A ----------
    L = legs_A(M); L['b1'] = 1 / (1 + np.exp(-X1(L) @ w1))
    Ltr, Lte = L[L.day <= SPLIT], L[L.day > SPLIT]
    A = dict(n_legs=len(L), train=window(Ltr) | dict(n_legs=len(Ltr)), test=window(Lte) | dict(n_legs=len(Lte)))
    rho_tr, ll_tr = fit_rho(groups_of(Ltr)); A['rho_train_ask'] = rho_tr; A['rho_train_ask_ci95'] = boot_rho(ll_tr)
    rho_trb, ll_trb = fit_rho(groups_of(Ltr, 'b1')); A['rho_train_B1marg'] = rho_trb; A['rho_train_B1marg_ci95'] = boot_rho(ll_trb)
    r_te, ll_te = fit_rho(groups_of(Lte)); A['rho_test_ask_descr'] = r_te; A['rho_test_ask_ci95'] = boot_rho(ll_te)
    st = {}
    for lg in ('nba', 'nhl'):
        r, l = fit_rho(groups_of(L[L.lg == lg])); st[f'league:{lg}'] = dict(rho=r, ci95=boot_rho(l), n_games=len(l))
    for s in sorted(L[L.lg == 'nba'].series.unique()):
        g = groups_of(L[L.series == s])
        if len(g) >= 30: r, l = fit_rho(g); st[f'series:{s}'] = dict(rho=r, ci95=boot_rho(l), n_games=len(l))
    r, l = fit_rho(groups_of(L[L.side == 'yes'])); st['side:yes_only'] = dict(rho=r, ci95=boot_rho(l), n_games=len(l))
    A['stability_all_days_descr'] = st
    # bundles
    rng = np.random.default_rng(4702); rows = []
    for gm, g in Lte.groupby('gm'):
        q, yy, qb = g.a.values, g.y.values, g.b1.values
        for k in range(2, 11):
            if len(g) < k: continue
            for _ in range(30):
                i = rng.choice(len(g), k, replace=False)
                rows.append(dict(gm=gm, k=k, y=float(yy[i].min()), PI=float(np.prod(q[i])), PC=float((cond(q[i], rho_tr).prod(0) * GH_W).sum()),
                                 PIb=float(np.prod(qb[i])), PCb=float((cond(qb[i], rho_trb).prod(0) * GH_W).sum())))
    Bd = pd.DataFrame(rows); yb = Bd.y.values
    def sc(p): return (p - yb) ** 2, -(yb * np.log(np.clip(p, 1e-9, 1)) + (1 - yb) * np.log(np.clip(1 - p, 1e-9, 1)))
    res = dict(n_bundles=len(Bd), n_games=int(Bd.gm.nunique()))
    for nm in ('PI', 'PC', 'PIb', 'PCb'):
        b_, l_ = sc(Bd[nm].values); res[f'brier_{nm}'] = round(float(b_.mean()), 5); res[f'll_{nm}'] = round(float(l_.mean()), 5)
        z = logit(Bd[nm].values); w = fit_logit(np.c_[np.ones(len(z)), z], yb); res[f'calib_slope_{nm}'] = round(float(w[1]), 3); res[f'calib_int_{nm}'] = round(float(w[0]), 3)
    for a_, b_ in (('PI', 'PC'), ('PIb', 'PCb'), ('PI', 'PCb')):
        res[f'brier_{a_}_minus_{b_}'] = clus_ci(sc(Bd[a_].values)[0] - sc(Bd[b_].values)[0], Bd.gm.values, seed=4703)
        res[f'll_{a_}_minus_{b_}'] = clus_ci(sc(Bd[a_].values)[1] - sc(Bd[b_].values)[1], Bd.gm.values, seed=4703)
    res['C_improves_on_I_askmarg'] = bool(res['brier_PI_minus_PC'][1] > 0 and res['ll_PI_minus_PC'][1] > 0)
    res['per_k'] = {int(k): dict(n=len(x), realized=round(float(x.y.mean()), 4), PI=round(float(x.PI.mean()), 4), PC=round(float(x.PC.mean()), 4),
                                  PIb=round(float(x.PIb.mean()), 4), PCb=round(float(x.PCb.mean()), 4),
                                  ll_PI=round(float(sc_k(x, 'PI')), 4), ll_PC=round(float(sc_k(x, 'PC')), 4)) for k, x in Bd.groupby('k')}
    A['bundles_test'] = res
    # miss counts
    mc = dict(logscore_I=0.0, logscore_C=0.0, sq=0.0, varI=0.0, varC=0.0, bI=0.0, bC=0.0, n=0)
    for gm, g in Lte.groupby('gm'):
        q, m = g.a.values, int((1 - g.y.values).sum()); fI, fC = miss_pmf(q, 0.0), miss_pmf(q, rho_tr); ks = np.arange(len(fI)); Em = float((ks * fI).sum())
        mc['logscore_I'] += np.log(max(fI[m], 1e-300)); mc['logscore_C'] += np.log(max(fC[m], 1e-300)); mc['sq'] += (m - Em) ** 2
        mc['varI'] += float((ks ** 2 * fI).sum() - Em ** 2); mc['varC'] += float((ks ** 2 * fC).sum() - (ks * fC).sum() ** 2)
        mc['bI'] += (1 - fI[:2].sum() - (m >= 2)) ** 2; mc['bC'] += (1 - fC[:2].sum() - (m >= 2)) ** 2; mc['n'] += 1
    A['miss_count_test'] = dict(n_games=mc['n'], mean_logscore_I=round(mc['logscore_I'] / mc['n'], 4), mean_logscore_C=round(mc['logscore_C'] / mc['n'], 4),
                                dispersion_vs_I=round(mc['sq'] / mc['varI'], 3), dispersion_vs_C=round(mc['sq'] / mc['varC'], 3),
                                brier_Pge2_I=round(mc['bI'] / mc['n'], 4), brier_Pge2_C=round(mc['bC'] / mc['n'], 4))
    # A14 / BIG44
    ex = json.load(open(os.path.join(H, 'exp41_idea58_results.json'))); chk = {}
    for x in ex['A_rows']:
        if x['src'].startswith('receipt:') and x['tag'] in ('A14', 'BIG44'):
            lg = pd.DataFrame(x['legs']); lg['res'] = [kalshi_result(t) for t in lg.t]
            lg['gm'] = lg.t.str.split('-').str[1]; lg['pf'] = lg.t.str.split('-').str[0]
            pI = float(np.prod(lg.a)); pC = 1.0
            for gm, g in lg.groupby('gm'): pC *= float((cond(g.a.values, rho_tr).prod(0) * GH_W).sum())
            miss = [t for t, r in zip(lg.t, lg.res) if r == 'no']; pend = int(lg.res.isna().sum())
            sizes = lg.groupby('gm').size()
            chk[x['tag']] = dict(n_legs=len(lg), games=int(lg.gm.nunique()), max_legs_one_game=int(sizes.max()), joint_I=round(pI, 5), joint_C=round(pC, 5),
                                 ratio_C_over_I=round(pC / pI, 3), exp_misses=round(float((1 - lg.a).sum()), 2), misses=len(miss), pending=pend, missed_legs=miss,
                                 misses_by_game={k: int(v) for k, v in lg[lg.res == 'no'].groupby('gm').size().items()})
    A['A14_BIG44'] = chk; OUT['A'] = A
    json.dump(OUT, open(os.path.join(H, 'exp47_results.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
def sc_k(x, nm):
    p = np.clip(x[nm].values, 1e-9, 1 - 1e-9); y = x.y.values; return float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))
if __name__ == '__main__':
    main()
