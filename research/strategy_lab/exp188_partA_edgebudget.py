"""Exp 188 Part A: IDEA-243 edge budget (V-243a). Spec exp188_SPEC_exploratory.md (hash-locked before this script ran). Read-only, no network."""
import os, sys, json, math, time, collections, random
import numpy as np, pandas as pd
from multiprocessing import Pool as MPPool
SD = '/workspace/master-betting/research/strategy_lab'; sys.path.insert(0, SD)
import exp186_lib as L
TR = L.TR; NS = L.NS; mu_at = L.mu_at
SEED = 243; B = 4000
rng = np.random.default_rng(SEED)
OUT = dict(spec_sha256=open(f'{SD}/exp188_SHA256_spec.txt').read().split()[0])
rows = json.load(open(f'{SD}/exp186_partB_joint_results.json'))['rows']
fills = [r for r in rows if r['kind'] == 'fill']; quotes = [r for r in rows if r['kind'] == 'quote']
for r in rows: r['q'] = r['mult'] / r['F']; r['mu'] = r['F'] / r['mult']
SATF = 780.0
def nights_of(rs): return sorted({r['night'] for r in rs})
def gm(v): return float(np.exp(np.mean(np.log(v))))
def boot_gm(rs, B=B):
    ns = nights_of(rs)
    if len(ns) < 2: return None
    by = collections.defaultdict(list)
    for r in rs: by[r['night']].append(r['q'])
    out = []
    for _ in range(B):
        pick = rng.integers(len(ns), size=len(ns)); v = [x for i in pick for x in by[ns[i]]]; out.append(gm(v))
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]
BINS = [('2-3', 2, 3), ('4-7', 4, 7), ('8-15', 8, 15), ('16-30', 16, 30), ('31-60', 31, 60), ('>60', 61, 999)]
def binstats(rs):
    o = {}
    for lab, lo, hi in BINS:
        x = [r for r in rs if lo <= r['n'] <= hi]
        if not x: o[lab] = dict(n=0); continue
        q = [r['q'] for r in x]; o[lab] = dict(n=len(x), nights=len(nights_of(x)), median_q=round(float(np.median(q)), 4), gm_q=round(gm(q), 4), gm_CI95_night=boot_gm(x), n_saturated=sum(r['F'] > SATF for r in x))
    return o
unsat_f = [r for r in fills if r['F'] <= SATF]; unsat_dec = [r for r in unsat_f if r['night'] >= '2026-12-01']; unsat_q = [r for r in quotes if r['F'] <= SATF]
OUT['A1'] = dict(n_fills=len(fills), n_fills_unsat=len(unsat_f), n_fills_dec=len(unsat_dec), nights_fills=nights_of(fills), nights_quotes=nights_of(quotes),
                 date_min=min(r['night'] for r in fills), date_max=max(r['night'] for r in fills), n_days_fills=len(nights_of(fills)), n_days_dec=len(nights_of(unsat_dec)), label='TOO SHORT (6 fill nights; Dec 3 nights); TOO THIN above 60 legs',
                 n_range_fills=[min(r['n'] for r in fills), max(r['n'] for r in fills)],
                 bins_fills_all_unsat=binstats(unsat_f), bins_fills_dec_unsat=binstats(unsat_dec), bins_quotes_unsat_GROSS=binstats(unsat_q),
                 saturated_fills=[(r['night'], r['n'], round(r['F']), round(r['mult'], 1)) for r in fills if r['F'] > SATF])
def fitmu(rs):
    X = np.log([r['n'] for r in rs]); Y = np.log([r['mu'] for r in rs]); A = np.vstack([np.ones_like(X), X]).T; return np.linalg.lstsq(A, Y, rcond=None)[0]
def mu_boot(rs, ns_grid, B=B):
    nn = nights_of(rs); by = collections.defaultdict(list)
    for r in rs: by[r['night']].append(r)
    co = fitmu(rs); pt = {n: max(1.0, math.exp(co[0] + co[1] * math.log(n))) for n in ns_grid}; S = {n: [] for n in ns_grid}; bs = []
    for _ in range(B):
        pick = rng.integers(len(nn), size=len(nn)); x = [r for i in pick for r in by[nn[i]]]
        if len(x) < 4 or len({r['n'] for r in x}) < 2: continue
        c = fitmu(x); bs.append(float(c[1]))
        for n in ns_grid: S[n].append(max(1.0, math.exp(c[0] + c[1] * math.log(n))))
    return dict(a=round(float(co[0]), 4), b=round(float(co[1]), 4), b_CI95_night=[round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)],
                mu={str(n): dict(point=round(pt[n], 3), CI95_night=[round(float(np.percentile(S[n], 2.5)), 3), round(float(np.percentile(S[n], 97.5)), 3)]) for n in ns_grid}, n_boot_ok=len(bs))
NGRID = [2, 3, 5, 10, 20, 45, 90]
OUT['A1']['mu0_exp180'] = {str(n): {lv: round(mu_at(n, lv), 3) for lv in ('lo', 'point', 'hi')} for n in NGRID}
OUT['A1']['q_exp180_point'] = {str(n): round(1 / mu_at(n, 'point'), 4) for n in NGRID}
OUT['A1']['refit_fills_all_unsat'] = mu_boot(unsat_f, NGRID); OUT['A1']['refit_fills_dec_unsat'] = mu_boot(unsat_dec, NGRID)
OUT['A1']['extrapolation'] = dict(note='Exp 180 fit uses Dec 1-3 unsaturated fills; n<min or n>max of those fills is extrapolation, n>60 beyond data', fit_n_range=[min(r['n'] for r in unsat_dec), max(r['n'] for r in unsat_dec)])
# spearman n vs mu
from scipy.stats import spearmanr
OUT['A1']['spearman_n_mu_fills_unsat'] = [round(float(v), 3) for v in spearmanr([r['n'] for r in unsat_f], [r['mu'] for r in unsat_f])]
OUT['A1']['spearman_n_mu_dec_unsat'] = [round(float(v), 3) for v in spearmanr([r['n'] for r in unsat_dec], [r['mu'] for r in unsat_dec])]
# ---------------- A2 (i) independent closed form
ASKS = [0.60, 0.75, 0.85, 0.92, 0.97]
ind = {}
for lv in ('lo', 'point', 'hi'):
    for n in NGRID:
        mu = mu_at(n, lv)
        for a in ASKS:
            F = a ** (-n); m = F / mu; pay = min(m, SATF); sat = m > SATF
            r = (F / pay) ** (1.0 / n) - 1; e = a * r; imp = (a + e) > 0.999
            fee = 0.07 * a * (1 - a)
            ind[f'{lv}|{n}|{a}'] = dict(mu=round(mu, 3), F=round(F, 2), m=round(m, 2), saturated=bool(sat), e_star_pp=None if imp else round(100 * e, 3), e_star_plus_fee_pp=None if imp else round(100 * (e + fee), 3), impossible=bool(imp), rel_edge_pct=round(100 * r, 3))
OUT['A2_independent'] = ind
# ---------------- A2 (ii) typed rho, sampled pool tickets
def sample_ticket(P, E, n, r):
    o = [int(x) for x in r.permutation(E)]; tick = []
    for c in o:
        if len(tick) == n: break
        if c in tick: continue
        if P.compat(c, tick): tick.append(c)
    return tick if len(tick) == n else None
def ticket_struct(P, tick):
    by = collections.defaultdict(list)
    for i in tick: by[P.game[i]].append(i)
    groups = []
    for g, ix in by.items():
        legs = [TR.parse_leg(P.L[i][0], P.L[i][1]) for i in ix]; sd = [P.L[i][1] for i in ix]
        Rm, _ = L.corr_signed(legs, sd, signed=True); h = TR.hash_game(g) % 100000; X = None
        if len(ix) >= 5:
            try: Lc = np.linalg.cholesky(Rm + 1e-10 * np.eye(len(ix)))
            except np.linalg.LinAlgError: Lc = np.linalg.cholesky(L.nearest_psd(Rm) + 1e-8 * np.eye(len(ix)))
            X = np.random.default_rng(243 + h).standard_normal((NCRN, len(ix))) @ Lc.T
        groups.append((ix, Rm, h, X))
    return groups
NCRN = 100000
def joint(groups, p, seed=243):
    # Addendum 3: groups with k<=4 use the exact Genz cdf; k>=5 use common-random-number MC (draws fixed per ticket-game, reused across e) so P(e) is smooth and monotone.
    lp = 0.0
    for gi in groups:
        ix, Rm, h = gi[0], gi[1], gi[2]; k = len(ix)
        if k <= 4: lp += math.log(max(L.pall([p[i] for i in ix], Rm, seed=seed + h), 1e-300)); continue
        X = gi[3]; z = L.norm.ppf(np.clip(np.array([p[i] for i in ix]), 1e-9, 1 - 1e-9)); lp += math.log(max(float(np.all(X <= z[None, :], 1).mean()), 1.0 / NCRN))
    return math.exp(lp)
def solve_e(P, tick, groups, base, mu):
    F = math.exp(float(np.sum(-np.log(P.ask[tick])))); pay = min(F / mu, SATF)
    def ev(e):
        p = {i: min(max(base[i] + e, 1e-6), 0.999) for i in tick}; return pay * joint(groups, p)
    lo = -0.30; hi = 0.999 - float(np.max(base[tick]))
    if ev(hi) < 1.0: return None, F, pay
    if ev(lo) >= 1.0: return lo, F, pay
    for _ in range(11):
        mid = (lo + hi) / 2
        if ev(mid) >= 1.0: hi = mid
        else: lo = mid
    return (lo + hi) / 2, F, pay
PO = {}
def cell(args):
    night, n, a = args; P = PO[night]; r = np.random.default_rng([SEED, int(night[-2:]), n, int(a * 100)])
    E = [i for i in range(P.n) if abs(P.ask[i] - a) <= 0.04 and P.ask[i] >= 0.5]
    res = dict(night=night, n=n, a=a, eligible_legs=len(E), tickets=0)
    if len(E) < n: res['status'] = 'POOL_LT_N'; return res
    mu = mu_at(n, 'point'); ea = []; ec = []; gaps = []; asks = []; nimp = 0; nbad = 0; sats = 0; ngm = []
    for t in range(12):
        tick = sample_ticket(P, E, n, r)
        if tick is None: nbad += 1; continue
        groups = ticket_struct(P, tick)
        base_a = P.ask.copy(); base_c = P.p['cal_cap'].copy()
        e1, F, pay = solve_e(P, tick, groups, base_a, mu); e2, _, _ = solve_e(P, tick, groups, base_c, mu)
        if e1 is None or e2 is None: nimp += 1
        if e1 is not None: ea.append(e1)
        if e2 is not None: ec.append(e2)
        gaps.append(float(np.mean(P.ask[tick] - base_c[tick]))); asks.append(float(np.mean(P.ask[tick]))); sats += int(F / mu > SATF); ngm.append(len({P.game[i] for i in tick}))
    res.update(tickets=len(asks), n_impossible=nimp, n_unbuildable=nbad, n_saturated=sats)
    if len(asks) < 8: res['status'] = 'FEWER_THAN_8_TICKETS'; return res
    def q(v): return None if not v else dict(n=len(v), median_pp=round(100 * float(np.median(v)), 3), p10_pp=round(100 * float(np.percentile(v, 10)), 3), p90_pp=round(100 * float(np.percentile(v, 90)), 3))
    res.update(status='OK', mean_ask=round(float(np.mean(asks)), 4), mean_ask_minus_calcap_pp=round(100 * float(np.mean(gaps)), 3), mean_games=round(float(np.mean(ngm)), 1), e_star_ask_based=q(ea), e_star_cal_cap=q(ec))
    return res
if __name__ == '__main__':
    t0 = time.time()
    for night in ('2026-12-02', '2026-12-03'): PO[night] = L.Pool(night)
    OUT['pool_info'] = {nt: dict(n_legs=PO[nt].n, n_ask_ge_50=int((PO[nt].ask >= .5).sum())) for nt in PO}
    tasks = [(nt, n, a) for nt in PO for n in NGRID for a in ASKS]
    with MPPool(3) as pl: cells = pl.map(cell, tasks, chunksize=1)
    OUT['A2_typed'] = {f'{c["night"]}|{c["n"]}|{c["a"]}': c for c in cells}; OUT['A2_typed_runtime_s'] = round(time.time() - t0)
    OUT['date_min'] = '2026-12-02'; OUT['date_max'] = '2026-12-03'; OUT['n_days_pools'] = 2
    json.dump(OUT, open(f'{SD}/exp188_partA_edgebudget_results.json', 'w'), indent=1, default=str)
    print('A done', round(time.time() - t0), 's'); print(json.dumps(OUT['A1']['bins_fills_all_unsat'], default=str)[:1500]); print(OUT['A1']['mu0_exp180']); print(OUT['A1']['refit_fills_all_unsat']['b'], OUT['A1']['refit_fills_dec_unsat']['b'])
