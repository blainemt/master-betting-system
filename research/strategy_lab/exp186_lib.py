"""Exp 186 shared helpers. Spec exp186_SPEC_exploratory.md (hash-locked before use). Read-only on Exp 180 prefix / Exp 184 typed rho."""
import os, sys, math, json, collections, random
import numpy as np
from scipy.stats import norm, multivariate_normal
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'
sys.path.insert(0, SD); sys.path.insert(0, R)
import exp184_typed_rho as TR
from engine.sim import nearest_psd
_src = open(f'{SD}/exp180_partA_longticket.py').read(); _cut = _src.index("t0 = time.time(); out['cells']")
NS = {'__name__': 'e180prefix'}
exec(compile(_src[:_cut], 'e180prefix', 'exec'), NS)
Pool, build, evaluate, mu_at, TM, parse, fam = (NS[k] for k in ('Pool', 'build', 'evaluate', 'mu_at', 'TM', 'parse', 'fam'))
SAT = NS['SAT']; TOL = NS['TOL']; ITERS = NS['ITERS']; NREST = NS['NREST']; LAM = NS['LAM']
PROP = ('pts', 'reb', 'ast', 'tpm')

def corr_signed(legs, sides, signed=True, flat=False):
    n = len(legs); Rm = np.eye(n); typ = collections.Counter()
    for i in range(n):
        for j in range(i):
            r, t = TR.pair_rho(legs[i], legs[j], flat=flat)
            if signed and (not flat) and legs[i]['nba'] and legs[j]['nba'] and t != 'XG':
                r = r * (1 if sides[i] == sides[j] else -1)
            Rm[i, j] = Rm[j, i] = r; typ[t] += 1
    Rp = nearest_psd(Rm)
    return Rp, typ

def pall(ps, Rm, seed=186):
    ps = np.clip(np.asarray(ps, float), 1e-9, 1 - 1e-9); z = norm.ppf(ps); k = len(ps)
    if k == 0: return 1.0
    if k == 1: return float(ps[0])
    if k <= 12:
        try:
            p = float(multivariate_normal(mean=np.zeros(k), cov=Rm, allow_singular=True).cdf(z, allow_singular=True))
            if np.isfinite(p): return float(min(max(p, 0.0), 1.0))
        except Exception: pass
    rng = np.random.default_rng(seed)
    try: L = np.linalg.cholesky(Rm + 1e-10 * np.eye(k))
    except np.linalg.LinAlgError: L = np.linalg.cholesky(nearest_psd(Rm) + 1e-8 * np.eye(k))
    nsim = 400000; hit = 0
    for _ in range(4):
        x = rng.standard_normal((nsim // 4, k)) @ L.T; hit += int(np.all(x <= z[None, :], 1).sum())
    return hit / nsim

def ticket_P(P, tick, m, mode):
    """mode: 'typed' (signed, primary), 'typed_ag' (Exp 185 side-agnostic), 'flat' (analytic Exp 180), 'ind'."""
    if mode == 'ind': return float(np.prod(P.p[m][tick]))
    if mode == 'flat': return math.exp(P.logP(tick, m))
    by = collections.defaultdict(list)
    for i in tick: by[P.game[i]].append(i)
    lp = 0.0
    for g, ix in by.items():
        legs = [TR.parse_leg(P.L[i][0], P.L[i][1]) for i in ix]; sd = [P.L[i][1] for i in ix]
        Rm, _ = corr_signed(legs, sd, signed=(mode == 'typed'))
        lp += math.log(max(pall([P.p[m][i] for i in ix], Rm, seed=186 + TR.hash_game(g) % 100000), 1e-300))
    return math.exp(lp)

def build_shape(P, E, n, T, seed, cap, G, sel='cal_cap'):
    """SA as Exp 180 build() plus per-game cap and min distinct games. cap/G None -> identical to Exp 180 build()."""
    if cap is None and G is None: return build(P, E, n, T, seed, sel)
    if len(E) < n: return None, 'POOL_LT_N'
    ws = np.sort(P.w[E])
    if ws[-n:].sum() < T - TOL: return None, 'INFEASIBLE_MAX_WEIGHT'
    if ws[:n].sum() > T + TOL: return None, 'INFEASIBLE_MIN_WEIGHT'
    cap = cap or 10 ** 6; G = G or 1
    lnp = np.log(P.p[sel]); best = None
    for rs in range(NREST):
        r = np.random.default_rng(list(seed) + [rs]); o = [int(x) for x in r.permutation(E)]; tick = []; cnt = collections.Counter()
        for pas in (1, 2):
            for c in o:
                if len(tick) == n: break
                if c in tick or cnt[P.game[c]] >= cap: continue
                if pas == 1 and (cnt[P.game[c]] > 0 or len(cnt) >= G): continue
                if P.compat(c, tick): tick.append(c); cnt[P.game[c]] += 1
        if len(tick) < n: return None, 'COMPAT_PACK_LT_N'
        W = float(P.w[tick].sum()); lp = float(lnp[tick].sum()); cur = lp - LAM * max(0.0, abs(W - T) - TOL); inset = set(tick)
        ok0 = abs(W - T) <= TOL and len(cnt) >= G
        if ok0 and (best is None or lp > best[0]): best = (lp, list(tick))
        for it in range(ITERS):
            temp = .05 * (.001 / .05) ** (it / max(1, ITERS - 1)); pos = int(r.integers(n)); old = tick[pos]; c = int(E[int(r.integers(len(E)))])
            if c in inset: continue
            go, gc = P.game[old], P.game[c]
            if gc != go and cnt[gc] >= cap: continue
            ng = len(cnt) - (1 if (cnt[go] == 1 and gc != go) else 0) + (1 if (cnt[gc] == 0 and gc != go) else 0)
            if ng < G: continue
            nW = W - P.w[old] + P.w[c]; nlp = lp - lnp[old] + lnp[c]; no = nlp - LAM * max(0.0, abs(nW - T) - TOL)
            if not (no >= cur or r.random() < math.exp((no - cur) / temp)): continue
            others = tick[:pos] + tick[pos + 1:]
            if not P.compat(c, others): continue
            tick[pos] = c; inset.discard(old); inset.add(c); cnt[go] -= 1
            if cnt[go] == 0: del cnt[go]
            cnt[gc] += 1; W = nW; lp = nlp; cur = no
            if abs(W - T) <= TOL and len(cnt) >= G and (best is None or lp > best[0]): best = (lp, list(tick))
    return (best[1], 'OK') if best else (None, 'BUILD_FAILED_NO_FEASIBLE_FOUND')

def eval_ticket(P, tick, M):
    pay = min(M, SAT); d = dict(n=len(tick), F=round(float(math.exp(P.w[tick].sum())), 1), games=len({P.game[i] for i in tick}),
                                max_legs_one_game=max(collections.Counter(P.game[i] for i in tick).values()), pay=pay,
                                n_nba_prop=sum(1 for i in tick if TR.parse_leg(P.L[i][0])['nba']), n_no=sum(1 for i in tick if P.L[i][1] == 'no'))
    for m in ('cal_cap', 'ask'):
        for mode in ('typed', 'typed_ag', 'flat', 'ind'):
            Pm = ticket_P(P, tick, m, mode); d[f'P_{mode}_{m}'] = float(f'{Pm:.5g}'); d[f'EV_{mode}_{m}'] = round(pay * Pm, 5)
    return d

def neff(tlegs_games):
    gs = sorted({g for L in tlegs_games for g in L}); V = np.zeros((len(tlegs_games), len(gs)))
    for i, L in enumerate(tlegs_games):
        for g in L: V[i, gs.index(g)] += 1
    Vn = V / np.linalg.norm(V, axis=1, keepdims=True); ev = np.clip(np.linalg.eigvalsh(Vn @ Vn.T), 0, None); return float(ev.sum() ** 2 / (ev ** 2).sum())
