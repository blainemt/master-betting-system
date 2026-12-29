"""IDEA-251 scoring. PREREG.md committed first (see git log). Reads /tmp/bkfc_legs.pkl written by build_legs.py. Paper only, read-only."""
import os, sys, json, math, time, glob, collections
import numpy as np, pandas as pd
from scipy.stats import nbinom
from sklearn.linear_model import LogisticRegression
R = '/workspace/master-betting'; OUT = f'{R}/research/model_continuous/bk_fc_disagreement_2026-12-04'
T0 = time.time(); B = 2000; SEED = 20261203
D = pd.read_pickle('/tmp/bkfc_legs.pkl'); D = D[D.has_mu].copy().reset_index(drop=True)
D['A'] = D.LIVE_clean
GRID = [2, 3, 4, 5, 6, 8, 10, 12, 16, 24, 32, 48, 64, 128]
EPS = 1e-4
lg = lambda p: np.log(np.clip(p, EPS, 1 - EPS) / (1 - np.clip(p, EPS, 1 - EPS)))
ll = lambda y, p: -(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6)))

def bk_vec(size, line, p, k):
    """Book-NB P(X>=k), same bisection as engine.book_floor.book_floor_prob but vectorised with per-leg size."""
    size = np.broadcast_to(np.asarray(size, float), line.shape); fl = np.floor(line)
    tail = lambda mu: nbinom.sf(fl, size, size / (size + mu))
    lo = np.zeros(len(line)); hi = np.maximum(10., 2 * (line + 1))
    for _ in range(60):
        m = tail(hi) < p
        if not m.any(): break
        hi = np.where(m, hi * 2, hi)
    for _ in range(48):
        mid = (lo + hi) / 2; t = tail(mid) < p; lo = np.where(t, mid, lo); hi = np.where(t, hi, mid)
    mu = (lo + hi) / 2
    return nbinom.sf(k - 1, size, size / (size + mu))

def mbucket(mkt, main):
    if mkt != 'points': return mkt
    return np.where(main < 10, 'pts_lt10', np.where(main < 15, 'pts_10_15', np.where(main < 20, 'pts_15_20', 'pts_ge20')))
D['mb'] = np.concatenate([mbucket(m, g.main.values) if m == 'points' else np.array([m] * len(g)) for m, g in [(m, D[D.mkt == m]) for m in D.mkt.unique()]]) if False else ''
for m in D.mkt.unique():
    i = D.mkt == m
    D.loc[i, 'mb'] = mbucket(m, D.loc[i, 'main'].values) if m == 'points' else m

# ---------------- bootstrap helpers (game-clustered, shared draws per subset) ----------------
def prep(g):
    ids = {}; idx = np.array([ids.setdefault(x, len(ids)) for x in g]); return idx, len(ids)
_W = {}
def draws(nC):
    if nC not in _W:
        rng = np.random.default_rng(SEED); _W[nC] = np.stack([np.bincount(rng.integers(nC, size=nC), minlength=nC) for _ in range(B)]).astype(float)
    return _W[nC]
def clus_mean(gid, vals, scale=1.0):
    vals = np.asarray(vals, float); idx, nC = prep(gid); cn = np.bincount(idx, minlength=nC).astype(float); cs = np.bincount(idx, weights=vals, minlength=nC)
    if nC < 2: return dict(mean=round(float(vals.mean()) * scale, 4), CI95=None, p=None)
    W = draws(nC); v = (W @ cs) / (W @ cn) * scale
    return dict(mean=round(float(vals.mean()) * scale, 4), CI95=[round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)],
                p=float((min((v <= 0).sum(), (v >= 0).sum()) * 2 + 1) / (B + 1)))
def holm(ps):
    order = sorted(ps, key=lambda k: ps[k]); out = {}; prev = 0; m = len(order)
    for i, k in enumerate(order): prev = max(prev, min(1.0, (m - i) * ps[k])); out[k] = round(prev, 5)
    return out
def cell(sub, pc):
    """hit - p in pp (y - p), game-clustered CI."""
    if len(sub) == 0: return dict(n=0)
    e = (sub.y.values - sub[pc].values) * 100; c = clus_mean(sub.gid.values, e)
    return dict(n=int(len(sub)), games=int(sub.gid.nunique()), dates=int(sub.date.nunique()), mean_p=round(float(sub[pc].mean()), 4), hit=round(float(sub.y.mean()), 4), gap_pp=c['mean'], CI95=c['CI95'],
                too_thin=bool(len(sub) < 200 or sub.gid.nunique() < 50))
def gain(sub, pa, pb):
    """LL(a) - LL(b) per leg; positive => b better. Returns mean, CI, p."""
    if len(sub) == 0: return dict(n=0)
    v = ll(sub.y.values, sub[pa].values) - ll(sub.y.values, sub[pb].values); c = clus_mean(sub.gid.values, v)
    return dict(n=int(len(sub)), games=int(sub.gid.nunique()), mean=round(c['mean'], 5), CI95=c['CI95'], p=c['p'])

def dbucket(d):
    d = d * 100
    return np.where(d <= -3, 'd<=-3', np.where(d < 3, 'mid', 'd>=+3'))

# ---------------- per-market pipeline ----------------
def pipeline(mk, verbose=True):
    X = D[D.mkt == mk].copy(); tr = X[X.split == 'train']; te_idx = X.split == 'test'
    out = {}
    # --- 3. BK_fixed: size refit on TRAIN, keyed by main bucket (points) or market
    sel = tr[tr.BK_clean >= .70]
    sizes = {}; fitinfo = {}
    keys = sorted(X.mb.unique())
    def fit_size(s):
        best = None; res = []
        for g in GRID:
            p = bk_vec(g, s.main.values, s.pmain.values, s.k.values); L = float(ll(s.y.values, p).mean()); res.append((g, round(L, 5)))
            if best is None or L < best[1]: best = (g, L)
        return best[0], res
    pooled, pres = fit_size(sel)
    for key in keys:
        s = sel[sel.mb == key] if mk == 'points' else sel
        if len(s) >= 500 and mk == 'points': sizes[key], r_ = fit_size(s); fitinfo[key] = dict(n_train=int(len(s)), size=sizes[key], pooled_fallback=False)
        else: sizes[key] = pooled; fitinfo[key] = dict(n_train=int(len(s)), size=pooled, pooled_fallback=(mk == 'points'))
    out['bk_fix'] = dict(pooled_size=pooled, pooled_grid_logloss=pres, by_bucket=fitinfo, n_train_sel=int(len(sel)), clean_size_for_ref=None)
    X['size_fix'] = X.mb.map(sizes).astype(float)
    X['BKf'] = bk_vec(X.size_fix.values, X.main.values, X.pmain.values, X.k.values)
    pl = LogisticRegression(penalty=None, max_iter=2000).fit(lg(sel.BK_clean.values).reshape(-1, 1), sel.y.values)
    X['BKp'] = 1 / (1 + np.exp(-(pl.intercept_[0] + pl.coef_[0, 0] * lg(X.BK_clean.values))))
    out['bk_platt'] = dict(intercept=round(float(pl.intercept_[0]), 4), slope=round(float(pl.coef_[0, 0]), 4))
    X['d'] = X.BKf - X.FC_clean; X['dp'] = X.BKp - X.FC_clean; X['d_raw'] = X.BK_clean - X.FC_clean; X['d_ship'] = X.BK_shipped - X.FC_shipped
    tr = X[X.split == 'train']
    med_d = float(tr[tr.A >= .80].d.median()); med_dp = float(tr[tr.A >= .80].dp.median()); out['median_d_train_pool'] = round(med_d * 100, 3); out['median_d_platt'] = round(med_dp * 100, 3)
    out['median_d_raw_test_pool'] = round(float(X[te_idx & (X.A >= .80)].d_raw.median() * 100), 3); out['median_d_fixed_test_pool'] = round(float(X[te_idx & (X.A >= .80)].d.median() * 100), 3)
    # --- 4. arms
    fs = {}
    def feats(Z, kind, dcol='d', med=med_d, BKcol='BKf'):
        dd = (Z[dcol].values - med) * 100
        base = [lg(Z.FC_clean.values), lg(Z[BKcol].values)]
        if kind == 'B0': return np.column_stack([lg(Z.A.values)])
        if kind == 'B': return np.column_stack(base)
        if kind == 'C1': return np.column_stack(base + [dd])
        if kind == 'C2': return np.column_stack(base + [dd, (Z[dcol].values * 100 < 3).astype(float)])
        if kind == 'C3': return np.column_stack(base + [dd, (Z[dcol].values * 100 < 3).astype(float), np.abs(dd)])
    trs = tr[(tr.A >= .70)]
    def run_arms(dcol, med, BKcol, tag):
        coefs = {}
        for kind in ('B0', 'B', 'C1', 'C2', 'C3'):
            F = feats(trs, kind, dcol, med, BKcol); mu_, sd_ = F.mean(0), F.std(0)
            m = LogisticRegression(penalty=None, max_iter=5000).fit((F - mu_) / sd_, trs.y.values)
            Fa = (feats(X, kind, dcol, med, BKcol) - mu_) / sd_; X[f'p{kind}{tag}'] = m.predict_proba(Fa)[:, 1]
            coefs[kind] = dict(coef_z=[round(float(c), 4) for c in m.coef_[0]], intercept=round(float(m.intercept_[0]), 4), n_train=int(len(trs)))
        return coefs
    out['coefs'] = run_arms('d', med_d, 'BKf', '')
    out['coefs_plattBK'] = run_arms('dp', med_dp, 'BKp', '_pl')
    X['pA'] = X.A
    X['db'] = dbucket(X.d.values); X['db_raw'] = dbucket(X.d_raw.values); X['db_ship'] = dbucket(X.d_ship.values); X['db_pl'] = dbucket(X.dp.values)
    return X, out

def tables(X, out, mk, primary):
    te = X[X.split == 'test']; P = te[te.A >= .80].copy(); arms = ['A', 'B0', 'B', 'C1', 'C2', 'C3']; pc = {a: f'p{a}' for a in arms}
    out['pool'] = dict(n=int(len(P)), games=int(P.gid.nunique()), dates=int(P.date.nunique()), hit=round(float(P.y.mean()), 4), meanA=round(float(P.A.mean()), 4))
    out['d_distribution_fixed_pool_pp'] = {str(q): round(float(P.d.quantile(q) * 100), 2) for q in (.05, .25, .5, .75, .95)}
    out['d_distribution_raw_pool_pp'] = {str(q): round(float(P.d_raw.quantile(q) * 100), 2) for q in (.05, .25, .5, .75, .95)}
    # BK dispersion diagnostics
    dg = {}
    for sp, S in (('train', X[X.split == 'train']), ('test', te)):
        for nm, col in (('BK_clean', 'BK_clean'), ('BK_fixed', 'BKf'), ('BK_platt', 'BKp')):
            s = S[S[col] >= .80]; dg[f'{sp}|{nm}>=.80'] = cell(s, col)
    for nm, col, bcol in (('BK_clean', 'BK_clean', 'db_raw'), ('BK_fixed', 'BKf', 'db')):
        for b in ('d<=-3', 'mid', 'd>=+3'): dg[f'poolA>=.80|{nm}|{bcol}={b}'] = cell(P[P[bcol] == b], col)
    out['bk_dispersion_diagnostics_hit_minus_p'] = dg
    # main table (pool P, fixed legs): arms x buckets
    main_t = {}
    for a in arms:
        main_t[a] = {'ALL': cell(P, pc[a])}
        for b in ('d<=-3', 'mid', 'd>=+3'): main_t[a][b] = cell(P[P.db == b], pc[a])
    out['main_table_pool_fixed_d'] = main_t
    out['A_raw_d_buckets_pool'] = {b: cell(P[P.db_raw == b], 'pA') for b in ('d<=-3', 'mid', 'd>=+3')}
    # log loss
    llt = {}
    for a in arms: llt[a] = dict(ll_pool=round(float(ll(P.y.values, P[pc[a]].values).mean()), 5), brier_pool=round(float(((P.y.values - P[pc[a]].values) ** 2).mean()), 5),
                                 ll_test_universe=round(float(ll(te.y.values, te[pc[a]].values).mean()), 5))
    out['logloss_brier'] = llt
    G = {}
    for pair in (('A', 'B0'), ('A', 'B'), ('A', 'C1'), ('B0', 'B'), ('B', 'C1'), ('B', 'C2'), ('B', 'C3'), ('C1', 'C2')):
        a, b = pair; G[f'{a}->{b}'] = dict(pool=gain(P, pc[a], pc[b]), universe=gain(te, pc[a], pc[b]), by_bucket={bk: gain(P[P.db == bk], pc[a], pc[b]) for bk in ('d<=-3', 'mid', 'd>=+3')})
    hp = holm({k: G[f'B->{k}']['pool']['p'] for k in ('C1', 'C2', 'C3')}); out['holm_B_to_C_pool'] = hp
    out['gains_LLa_minus_LLb_positive_means_b_better'] = G
    # own selection (descriptive)
    own = {}
    for a in arms:
        S = te[te[pc[a]] >= .80]; own[a] = {'ALL': cell(S, pc[a])}
        for b in ('d<=-3', 'mid', 'd>=+3'): own[a][b] = cell(S[S.db == b], pc[a])
    out['own_selection_descriptive'] = own
    # pass rule
    c1 = G['B->C1']['pool']; mid = main_t['C1']['mid']; bulk = main_t['C1']['d>=+3']; bB = main_t['B']['d>=+3']; gb = G['B->C1']['by_bucket']['d>=+3']
    i_ = bool(c1['CI95'] and c1['CI95'][0] > 0 and hp['C1'] <= .05)
    ii_ = bool(mid['n'] and not mid['too_thin'] and abs(mid['gap_pp']) <= 1.0)
    iii_ = bool(gb['n'] and gb['mean'] >= 0 and abs(bulk['gap_pp']) <= max(1.0, abs(bB['gap_pp'])))
    out['PASS'] = dict(i_LLgain_CI_excl0_and_holm=i_, G_B_to_C1=c1, holm_p_C1=hp['C1'], ii_mid_gap_within_1pp=ii_, mid_gap_C1=mid, mid_gap_B=main_t['B']['mid'], mid_gap_A=main_t['A']['mid'],
                       iii_bulk_no_worse=iii_, bulk_gain=gb, bulk_gap_C1=bulk['gap_pp'], bulk_gap_B=bB['gap_pp'], PASS=bool(i_ and ii_ and iii_))
    if not primary: return
    # p-band x bucket
    pb_ = {}
    for lo, hi in ((.8, .85), (.85, .9), (.9, .95), (.95, 1.01)):
        S = P[(P.A >= lo) & (P.A < hi)]
        pb_[f'{lo}-{min(hi,1)}'] = {b: dict(A=cell(S[S.db == b], 'pA'), B=cell(S[S.db == b], 'pB')) for b in ('mid', 'd>=+3')}
    out['pband_x_bucket'] = pb_
    # counter-check a: books
    ca = {}
    ca['books_dist_pool'] = {str(k): int(v) for k, v in P.books.clip(upper=8).value_counts().sort_index().items()}
    for nm, S in (('books<=2', P[(P.books >= 0) & (P.books <= 2)]), ('books>=3', P[P.books >= 3])):
        ca[nm] = dict(pool=cell(S, 'pA'), mid_A=cell(S[S.db == 'mid'], 'pA'), mid_B=cell(S[S.db == 'mid'], 'pB'), mid_C1=cell(S[S.db == 'mid'], 'pC1'), bulk_A=cell(S[S.db == 'd>=+3'], 'pA'),
                      G_B_to_C1_pool=gain(S, 'pB', 'pC1'), mid_share=round(float((S.db == 'mid').mean()), 4) if len(S) else None)
    out['check_a_books'] = ca
    # c: main-line cross-tab
    cc = {}
    for mb in sorted(P.mb.unique()):
        S = P[P.mb == mb]; cc[mb] = dict(n=int(len(S)), share_of_pool=round(len(S) / len(P), 4), share_mid=round(float((S.db == 'mid').mean()), 4), share_of_mid=round(float(((S.db == 'mid').sum()) / (P.db == 'mid').sum()), 4),
            buckets={b: dict(A=cell(S[S.db == b], 'pA'), B=cell(S[S.db == b], 'pB'), C1=cell(S[S.db == b], 'pC1'), G_B_to_C1=gain(S[S.db == b], 'pB', 'pC1')) for b in ('mid', 'd>=+3')})
    out['check_c_main_bucket'] = cc
    Sx = P[P.mb != 'pts_lt10'] if 'pts_lt10' in set(P.mb) else P
    out['check_c_mid_excl_lt10'] = dict(A=cell(Sx[Sx.db == 'mid'], 'pA'), B=cell(Sx[Sx.db == 'mid'], 'pB'), C1=cell(Sx[Sx.db == 'mid'], 'pC1'), G_B_to_C1_pool=gain(Sx, 'pB', 'pC1'))
    # d: time stability
    P['mon'] = P.date.str[:7]; P['half'] = np.where(P.date < '2026-01-01', 'Oct-Dec', 'Jan-Apr')
    out['check_d_time'] = {h: dict(A_mid=cell(S[S.db == 'mid'], 'pA'), B_mid=cell(S[S.db == 'mid'], 'pB'), C1_mid=cell(S[S.db == 'mid'], 'pC1'), A_bulk=cell(S[S.db == 'd>=+3'], 'pA'), G_B_to_C1_pool=gain(S, 'pB', 'pC1'))
                           for h, S in P.groupby('half')}
    out['check_d_by_month'] = {m: dict(n=int(len(S)), mid_n=int((S.db == 'mid').sum()), A_gap_all=cell(S, 'pA')['gap_pp'], A_mid_gap=cell(S[S.db == 'mid'], 'pA')['gap_pp'] if (S.db == 'mid').sum() > 1 else None) for m, S in P.groupby('mon')}
    # e: TRAIN in-sample
    tr = X[X.split == 'train']; Ptr = tr[tr.A >= .80]
    out['check_e_train_in_sample'] = {b: dict(A=cell(Ptr[Ptr.db == b], 'pA'), B=cell(Ptr[Ptr.db == b], 'pB'), C1=cell(Ptr[Ptr.db == b], 'pC1')) for b in ('d<=-3', 'mid', 'd>=+3')}
    # sensitivity: Platt-BK variant of C1
    sens = {}
    Pp = P.copy()
    for a in ('B0', 'B', 'C1', 'C2', 'C3'): pass
    sens['bucket_platt_d'] = {b: dict(n=int((Pp.db_pl == b).sum())) for b in ('d<=-3', 'mid', 'd>=+3')}
    for a in ('B', 'C1', 'C2', 'C3'):
        sens[f'{a}_plattBK'] = {'ALL': cell(Pp, f'p{a}_pl'), **{b: cell(Pp[Pp.db_pl == b], f'p{a}_pl') for b in ('d<=-3', 'mid', 'd>=+3')}}
    sens['G_plattBK_B_to_C1'] = gain(Pp, 'pB_pl', 'pC1_pl'); sens['G_plattBK_B_to_C2'] = gain(Pp, 'pB_pl', 'pC2_pl'); sens['G_plattBK_B_to_C3'] = gain(Pp, 'pB_pl', 'pC3_pl')
    sens['A_mid_plattd'] = cell(Pp[Pp.db_pl == 'mid'], 'pA'); sens['A_bulk_plattd'] = cell(Pp[Pp.db_pl == 'd>=+3'], 'pA')
    out['sensitivity_platt_BK'] = sens

RES = dict(prereg='PREREG.md (commit before scoring)', B=B, seed=SEED)
# ----- reproduction of the Exp 191 claim on shipped constants (points, pool LIVE_shipped >= .80) -----
Xp, outp = pipeline('points')
te = Xp[Xp.split == 'test']; Ps = te[te.LIVE_shipped >= .80]
RES['reproduction_exp191_shipped'] = dict(pool_n=int(len(Ps)), pool_games=int(Ps.gid.nunique()), expected_pool_n=14452,
    pool=cell(Ps, 'LIVE_shipped'), **{b: cell(Ps[Ps.db_ship == b], 'LIVE_shipped') for b in ('d<=-3', 'mid', 'd>=+3')}, expected=dict(mid_n=1239, mid_gap=-3.90, le_m3_n=97, ge3_gap=0.16),
    BK_shipped_hit_minus_p_by_bucket={b: cell(Ps[Ps.db_ship == b], 'BK_shipped') for b in ('d<=-3', 'mid', 'd>=+3')})
print('repro', json.dumps(RES['reproduction_exp191_shipped']), round(time.time() - T0), flush=True)
tables(Xp, outp, 'points', True); RES['points'] = outp
print('points done', round(time.time() - T0), flush=True)
RES['secondary_V251a'] = {}
for mk in ('rebounds', 'assists', 'threes'):
    X_, o_ = pipeline(mk); te_ = X_[X_.split == 'test']; npool = int((te_.A >= .80).sum()); ng = int(te_[te_.A >= .80].gid.nunique())
    if mk == 'threes' and (npool < 300 or ng < 50): RES['secondary_V251a'][mk] = dict(skipped=f'pool n {npool}, games {ng} below the preregistered 300/50 floor'); continue
    tables(X_, o_, mk, False); RES['secondary_V251a'][mk] = o_
    print(mk, 'done', round(time.time() - T0), flush=True)
# ----- live plan rows (counts only) -----
rows = []
for f in sorted(glob.glob(f'{R}/research/plans/plan_*.json')):
    x = json.load(open(f))
    for r in x.get('list_a_soft', []): rows.append((r.get('league'), r.get('stat'), r.get('model_source'), r.get('book_nb'), r.get('model_incumbent'), (r.get('book_nb_anchor') or {}).get('n_books')))
L = pd.DataFrame(rows, columns=['league', 'stat', 'src', 'bk', 'inc', 'nb'])
Lb = L[L.bk.notna() & L.inc.notna()].copy(); Lb['d'] = (Lb.bk - Lb.inc) * 100
RES['check_b_live_plan_rows'] = dict(rows=int(len(L)), by_model_source={str(k): int(v) for k, v in L.src.value_counts(dropna=False).items()}, rows_without_book_nb=int(L.bk.isna().sum()), rows_with_both=int(len(Lb)),
    d_pp_quantiles={str(q): round(float(Lb.d.quantile(q)), 2) for q in (.05, .25, .5, .75, .95)}, share_mid_abs_lt3=round(float((Lb.d.abs() < 3).mean()), 4), share_d_ge3=round(float((Lb.d >= 3).mean()), 4), share_d_le_m3=round(float((Lb.d <= -3).mean()), 4),
    n_books_dist_both={str(k): int(v) for k, v in Lb.nb.value_counts(dropna=False).sort_index().items()},
    mid_share_by_nbooks={str(k): round(float((g.d.abs() < 3).mean()), 3) for k, g in Lb.groupby('nb')}, note='counts only; no outcomes')
RES['asks'] = 'NOT COMPUTABLE: no Kalshi asks for the 2025-10-21..2026-04-12 OOS legs (ask history starts 2026-11-06)'
RES['runtime_s'] = round(time.time() - T0)
json.dump(RES, open(f'{OUT}/results.json', 'w'), indent=1, default=str)
print('DONE', RES['runtime_s'])
