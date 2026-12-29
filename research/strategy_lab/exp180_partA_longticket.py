"""Exp 180 Part A: IDEA-231 / V-231a / V-231b long-ticket pricing. Spec exp180_SPEC_exploratory.md (hashed). Read-only on receipts; no network."""
import os, json, math, collections, time, re
import numpy as np
from scipy.stats import norm, spearmanr
from scipy.special import logsumexp
SD = '/workspace/master-betting/research/strategy_lab'; DRY = os.environ.get('EXP180_DRY') == '1'
src = open(f'{SD}/exp177_mc_cap_v122a_v227a.py').read(); ns = {'__name__': 'e177prefix'}
exec(compile(src[:src.index('# ---------------- assignments')], 'e177prefix', 'exec'), ns)
parse, gkey, strict, ASK, CAP, TM, VARS, cals = (ns[k] for k in ('parse', 'gkey', 'strict', 'ASK', 'CAP', 'TM', 'VARS', 'cals')); RHO = VARS['primary_R1.005'][0]
TOL = math.log(1.05); SAT = 780.0; SATEMP = None; ITERS = 6000 if not DRY else 600; NREST = 4 if not DRY else 1; K = 48; LAM = 100.0
nodes, wts = np.polynomial.hermite_e.hermegauss(K); LW = np.log(wts / math.sqrt(2 * math.pi)); SR, S1 = math.sqrt(RHO), math.sqrt(1 - RHO)
out = dict(spec_sha256=open(f'{SD}/exp180_SHA256_spec.txt').read().split()[0], rho=RHO, saturation_payout=SAT, tol=TOL, iters=ITERS, restarts=NREST, DRY=DRY)
# ---------------- markup (Exp 19/19b method)
pts = []
for x in TM:
    if x['m'] and x['m'] > 0: pts.append(dict(n=len(x['legs']), mu=1 / (x['m'] * x['p_ask_t']), F=1 / x['p_ask_t'], night=x['night'], tag=x['tag'], fill=x['m']))
extra = [dict(n=80, mu=1102.68 / 549.77, F=1102.68, night='2026-11-29', tag='A_1800', fill=549.77), dict(n=73, mu=402.68 / 252.64, F=402.68, night='2026-11-29', tag='B_600', fill=252.64)]
rng = np.random.default_rng(231)
def bins(P, nb=2000):
    r = {}
    for lab, lo, hi in (('<=10', 0, 10), ('11-20', 11, 20), ('21-35', 21, 35), ('36-50', 36, 50), ('>50', 51, 999)):
        S = [p['mu'] for p in P if lo <= p['n'] <= hi]
        if not S: r[lab] = dict(n=0); continue
        bs = [np.median(rng.choice(S, len(S))) for _ in range(nb)]; r[lab] = dict(n=len(S), median=round(float(np.median(S)), 3), CI=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)] if len(S) >= 5 else None)
    return r
unsat = [p for p in pts if p['F'] <= SAT]; sat = [p for p in pts if p['F'] > SAT]
out['markup'] = dict(n_tickets=len(pts), n_unsaturated_F_le_780=len(unsat), n_saturated=len(sat), date_min='2026-12-01', date_max='2026-12-03', n_days=3,
                     bins_all=bins(pts), bins_unsaturated=bins(unsat), spearman_all=[round(float(v), 3) for v in spearmanr([p['n'] for p in pts], [p['mu'] for p in pts])], spearman_unsat=[round(float(v), 3) for v in spearmanr([p['n'] for p in unsat], [p['mu'] for p in unsat])],
                     saturated_tickets=[(p['tag'], p['n'], round(p['F'], 0), round(p['fill'], 1), round(p['mu'], 2)) for p in sat], max_n_in_fit=max(p['n'] for p in unsat), n_over_45_in_fit=sum(p['n'] > 45 for p in unsat),
                     label='TOO SHORT (2 nights); TOO THIN above 45 legs')
def fit(P):
    X = np.array([math.log(p['n']) for p in P]); Y = np.array([math.log(p['mu']) for p in P]); A = np.vstack([np.ones_like(X), X]).T
    return np.linalg.lstsq(A, Y, rcond=None)[0]
def fitboot(P, B=4000 if not DRY else 300):
    co = fit(P); S = []
    for _ in range(B):
        ii = rng.integers(len(P), size=len(P)); S.append(fit([P[i] for i in ii]))
    return co, np.array(S)
NS = [20, 30, 45, 60, 90]
co, samp = fitboot(unsat); co2, samp2 = fitboot(unsat + extra)
def mu_at(n, level, c=co, s=samp):
    l = c[0] + c[1] * math.log(n); ls = s[:, 0] + s[:, 1] * math.log(n)
    return max(1.0, math.exp({'point': l, 'lo': float(np.percentile(ls, 10)), 'hi': float(np.percentile(ls, 90))}[level]))
out['markup']['fit_unsat'] = dict(a=round(float(co[0]), 4), b=round(float(co[1]), 4), b_CI80=[round(float(np.percentile(samp[:, 1], 10)), 4), round(float(np.percentile(samp[:, 1], 90)), 4)], mu0={str(n): {lv: round(mu_at(n, lv), 3) for lv in ('lo', 'point', 'hi')} for n in NS})
out['markup']['fit_unsat_plus_Nov29_extras'] = dict(a=round(float(co2[0]), 4), b=round(float(co2[1]), 4), b_CI80=[round(float(np.percentile(samp2[:, 1], 10)), 4), round(float(np.percentile(samp2[:, 1], 90)), 4)], mu0={str(n): round(mu_at(n, 'point', co2, samp2), 3) for n in NS}, note='A_1800/B_600 mu = stored posted_mult / filled (posted taken as fair at ask; assumption)')
# ---------------- pools
def fam(t):
    s = t.split('-')[0]
    if s in ('KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT'): return 'NBA props'
    if s.startswith('KXNHL'): return 'NHL'
    if s == 'KXNCAAMBSPREAD': return 'NCAAB spreads'
    return 'other'
class Pool:
    def __init__(s, night):
        s.night = night; legs = sorted({l for x in TM if x['night'] == night for l in x['legs'] if l[0] in ASK and l[0] in cals}); s.L = legs; n = len(legs); s.n = n
        s.info = [parse(t) for t, _ in legs]; s.game = [i['game'] for i in s.info]; s.side = [sd for _, sd in legs]; s.gk = [gkey(t, sd) for t, sd in legs]; s.sg = [i['kind'] in ('spread', 'ml') for i in s.info]
        s.base = [(i['ser'], i['game'], i['subj']) for i in s.info]; s.w = np.array([-math.log(ASK[t]) for t, _ in legs]); s.cu = np.array([float(np.mean(cals[t])) for t, _ in legs]); s.ask = np.array([ASK[t] for t, _ in legs])
        s.fam = [fam(t) for t, _ in legs]
        pr = {'cal_cap': np.array([min(s.cu[i], s.ask[i]) for i in range(n)]), 'ask': s.ask.copy(), 'cal_use': np.clip(s.cu, 1e-6, 1 - 1e-6)}
        s.p = {}; s.pe = {}
        for m, p in pr.items():
            p = np.clip(p, 1e-6, 1 - 1e-6); s.p[m] = p; pe = p.copy(); byg = collections.defaultdict(list)
            for i in range(n):
                if s.gk[i] is not None: byg[s.gk[i]].append(i)
            # nested: same series/game/subject (any side) share a strictness axis in sim(); replicate sim()'s grouping (gkey incl. side)
            for g, ix in byg.items():
                ix = sorted(ix, key=lambda i: -strict(*legs[i])); run = 0.0
                for i in ix: run = max(run, p[i]); pe[i] = run
            s.pe[m] = pe
        s.ell = {m: norm.logcdf((norm.ppf(s.pe[m])[:, None] - SR * nodes[None, :]) / S1) for m in s.pe}   # n x K
    def compat(s, c, others):
        for o in others:
            if s.game[o] != s.game[c]: continue
            if s.gk[c] is not None and s.gk[c] == s.gk[o]: return False
            if s.sg[c] and s.sg[o] and (s.info[c]['subj'] != s.info[o]['subj'] or s.info[c]['kind'] != s.info[o]['kind']): return False
            if s.base[c] == s.base[o] and s.side[c] != s.side[o]:
                a, b = (c, o) if s.side[c] == 'yes' else (o, c); la, lb = s.info[a]['line'], s.info[b]['line']
                if la is None or lb is None or lb <= la: return False
        return True
    def logP(s, tick, m):
        by = collections.defaultdict(lambda: np.zeros(K))
        for i in tick: by[s.game[i]] += s.ell[m][i]
        return float(sum(logsumexp(LW + v) for v in by.values()))
    def pack(s, E, trials=200, seed=0):
        r = np.random.default_rng(seed); best = 0
        for _ in range(trials if not DRY else 20):
            o = list(r.permutation(E)); ch = []
            for c in o:
                if s.compat(int(c), ch): ch.append(int(c))
            best = max(best, len(ch))
        return best
def build(P, E, n, T, seed, sel='cal_cap'):
    """single-ticket SA (Addendum 1): SELECTION objective = sum ln p_sel (independent, so the builder cannot harvest the assumed positive within-game correlation), constraint |sum w - T| <= TOL. sel='cal_cap' primary; sel='cal_use' = optimistic arm."""
    if len(E) < n: return None, 'POOL_LT_N'
    ws = np.sort(P.w[E])
    if ws[-n:].sum() < T - TOL: return None, 'INFEASIBLE_MAX_WEIGHT'
    if ws[:n].sum() > T + TOL: return None, 'INFEASIBLE_MIN_WEIGHT'
    lnp = np.log(P.p[sel]); best = None
    for rs in range(NREST):
        r = np.random.default_rng(seed + [rs]); o = list(r.permutation(E)); tick = []
        for c in o:
            if len(tick) == n: break
            if P.compat(int(c), tick): tick.append(int(c))
        if len(tick) < n: return None, 'COMPAT_PACK_LT_N'
        W = float(P.w[tick].sum()); lp = float(lnp[tick].sum()); cur = lp - LAM * max(0.0, abs(W - T) - TOL); inset = set(tick)
        if abs(W - T) <= TOL and (best is None or lp > best[0]): best = (lp, list(tick))
        for it in range(ITERS):
            temp = .05 * (.001 / .05) ** (it / max(1, ITERS - 1)); pos = int(r.integers(n)); old = tick[pos]; c = int(E[int(r.integers(len(E)))])
            if c in inset: continue
            nW = W - P.w[old] + P.w[c]; nlp = lp - lnp[old] + lnp[c]; no = nlp - LAM * max(0.0, abs(nW - T) - TOL)
            if not (no >= cur or r.random() < math.exp((no - cur) / temp)): continue
            others = tick[:pos] + tick[pos + 1:]
            if not P.compat(c, others): continue
            tick[pos] = c; inset.discard(old); inset.add(c); W = nW; lp = nlp; cur = no
            if abs(W - T) <= TOL and (best is None or lp > best[0]): best = (lp, list(tick))
    return (best[1], 'OK') if best else (None, 'BUILD_FAILED_NO_FEASIBLE_FOUND')
def evaluate(P, tick, M):
    d = dict(n=len(tick), F=round(float(math.exp(P.w[tick].sum())), 1), games=len({P.game[i] for i in tick}), mean_ask=round(float(P.ask[tick].mean()), 4), mean_cal_use=round(float(P.cu[tick].mean()), 4))
    pay = min(M, SAT); payemp = min(M, SATEMP) if d['F'] > SAT else M; d['max_legs_one_game'] = max(collections.Counter(P.game[i] for i in tick).values())
    for m in ('cal_cap', 'ask', 'cal_use'):
        lp = P.logP(tick, m); Pm = math.exp(lp); d[f'P_{m}'] = Pm; d[f'EM_{m}'] = round(float((1 - P.p[m][tick]).sum()), 3); d[f'EV_per_$1_{m}'] = round(pay * Pm, 4); d[f'EV_per_$1_{m}_uncapped_payout'] = round(M * Pm, 4); d[f'EV_per_$1_{m}_satemp'] = round(payemp * Pm, 4)
    d['P_independent_cal_cap'] = float(np.prod(P.p['cal_cap'][tick])); d['EV_per_$1_independent_cal_cap'] = round(pay * d['P_independent_cal_cap'], 4)
    for k in list(d):
        if k.startswith('P_'): d[k] = float(f'{d[k]:.4g}')
    return d
SATEMP = float(np.median([p['fill'] for p in sat])); out['saturated_empirical_payout_median_fill'] = round(SATEMP, 1)
# ---------------- cells
t0 = time.time(); out['cells'] = {}; out['pool_info'] = {}
FLOORS = {'.75 (TEST-ONLY)': .75, '.80 (PRIMARY)': .80, '.85': .85, '.90': .90}
MS = [250, 750, 1000]; LEVELS = ('lo', 'point', 'hi')
for night in ('2026-12-02', '2026-12-03'):
    P = Pool(night); out['pool_info'][night] = dict(pool_legs=P.n, pool_games=len(set(P.game)), date_min=night, date_max=night, n_days=1, n_games=len(set(P.game)), by_floor={}, by_family_floor80={})
    for fn, f in FLOORS.items():
        E = [i for i in range(P.n) if P.cu[i] >= f]; out['pool_info'][night]['by_floor'][fn] = dict(eligible_legs=len(E), eligible_games=len({P.game[i] for i in E}), max_compatible_legs=P.pack(E, seed=int(night[-2:])), contains_90_compatible=None)
        out['pool_info'][night]['by_floor'][fn]['contains_90_compatible'] = out['pool_info'][night]['by_floor'][fn]['max_compatible_legs'] >= 90
    for fm in ('NBA props', 'NCAAB spreads', 'NHL'):
        E = [i for i in range(P.n) if P.cu[i] >= .80 and P.fam[i] == fm]; out['pool_info'][night]['by_family_floor80'][fm] = dict(eligible_legs=len(E), max_compatible_legs=P.pack(E, seed=int(night[-2:]) + 7))
    print(night, 'pools', round(time.time() - t0), 's', flush=True)
    def cell(E, n, M, lv, seed, extra=None, sel='cal_cap'):
        T = math.log(M * mu_at(n, lv)); tick, st = build(P, E, n, T, seed, sel)
        r = dict(n=n, M=M, selection=sel, markup_level=lv, mu0=round(mu_at(n, lv), 3), target_ln_F=round(T, 3), status=st, extrapolated_n_gt_80=n > 80, beyond_Dec23_fills_n_gt_60=n > 60)
        if tick: r |= evaluate(P, tick, M)
        if extra: r |= extra
        return r
    key = lambda *a: '|'.join(str(x) for x in a)
    for fn, f in FLOORS.items():
        E = [i for i in range(P.n) if P.cu[i] >= f]
        for M in MS:
            for n in NS:
                for lv in (LEVELS if fn.startswith('.80') else ('point',)):
                    out['cells'][key('main', night, fn, M, n, lv)] = cell(E, n, M, lv, [180, 1, int(night[-2:]), int(f * 100), M, n, LEVELS.index(lv)])
        if fn.startswith('.80'):
            for M in MS:
                for n in NS: out['cells'][key('optimistic_sel_cal_use', night, fn, M, n, 'point')] = cell(E, n, M, 'point', [180, 9, int(night[-2:]), M, n], sel='cal_use')
        print(night, 'floor', fn, round(time.time() - t0), 's', flush=True)
    for fm in ('NBA props', 'NCAAB spreads', 'NHL'):
        E = [i for i in range(P.n) if P.cu[i] >= .80 and P.fam[i] == fm]
        for M in MS:
            for n in NS: out['cells'][key('V231a', night, fm, M, n, 'point')] = cell(E, n, M, 'point', [180, 2, int(night[-2:]), len(fm), M, n])
    # V-231b at M=1000, floor .80
    for bn, (lo, hi) in {'A ask .90-.94 (~.92)': (.90, .94), 'B ask .78-.83 (~.80)': (.78, .83)}.items():
        E = [i for i in range(P.n) if P.cu[i] >= .80 and lo <= P.ask[i] <= hi]
        wbar = float(np.mean(P.w[E])) if E else None
        if not E: out['cells'][key('V231b', night, bn)] = dict(status='EMPTY_BAND'); continue
        n = 30
        for _ in range(8): n_new = int(round(math.log(1000 * mu_at(max(2, n), 'point')) / wbar)); 
        n = n_new
        for _ in range(8):
            n_new = int(round(math.log(1000 * mu_at(max(2, n), 'point')) / wbar))
            if n_new == n: break
            n = n_new
        out['cells'][key('V231b', night, bn)] = cell(E, n, 1000, 'point', [180, 3, int(night[-2:]), int(lo * 100)], dict(band=bn, band_eligible_legs=len(E), mean_w_in_band=round(wbar, 4), band_max_compatible_legs=P.pack(E, 100, seed=3)))
    print(night, 'done', round(time.time() - t0), 's', flush=True)
# ---------------- flag rule: 90 vs 30 legs, floor .80, same night/target/level
flags = {}
for night in ('2026-12-02', '2026-12-03'):
    for M in MS:
        a = {lv: out['cells'].get(f'main|{night}|.80 (PRIMARY)|{M}|90|{lv}') for lv in LEVELS}; b = {lv: out['cells'].get(f'main|{night}|.80 (PRIMARY)|{M}|30|{lv}') for lv in LEVELS}
        ok = all(c and c['status'] == 'OK' for c in (a['point'], b['point'], a['lo'], a['hi'], b['lo'], b['hi']))
        if not ok: flags[f'{night}|{M}'] = dict(status='NOT COMPARABLE', status_90=a['point'] and a['point']['status'], status_30=b['point'] and b['point']['status']); continue
        res = {}
        for meas in ('cal_cap', 'ask'):
            ev = lambda c: math.log(c[f'EV_per_$1_{meas}']) if c[f'EV_per_$1_{meas}'] > 0 else -50
            s90 = (ev(a['hi']) - ev(a['lo'])) / (math.log(a['hi']['mu0']) - math.log(a['lo']['mu0'])) if a['hi']['mu0'] != a['lo']['mu0'] else -1.0
            s30 = (ev(b['hi']) - ev(b['lo'])) / (math.log(b['hi']['mu0']) - math.log(b['lo']['mu0'])) if b['hi']['mu0'] != b['lo']['mu0'] else -1.0
            pt = ev(a['point']) - ev(b['point']); l90 = samp[:, 0] + samp[:, 1] * math.log(90); l30 = samp[:, 0] + samp[:, 1] * math.log(30)
            d = pt + s90 * (l90 - (co[0] + co[1] * math.log(90))) - s30 * (l30 - (co[0] + co[1] * math.log(30))); lo_, hi_ = float(np.percentile(d, 10)), float(np.percentile(d, 90))
            res[meas] = dict(EV_90=a['point'][f'EV_per_$1_{meas}'], EV_30=b['point'][f'EV_per_$1_{meas}'], ratio_90_over_30=round(math.exp(pt), 3), dlnEV_point=round(pt, 3), dlnEV_band80=[round(lo_, 3), round(hi_, 3)],
                             flag=('WORSE beyond the markup CI' if hi_ < 0 else 'worse at the point, within the markup CI' if pt < 0 else 'not worse'))
        flags[f'{night}|{M}'] = res | dict(extrapolated='EXTRAPOLATED: n=90 > 80 filled max (A_1800) and > 60 Dec 2-3 max')
out['flag_90_vs_30'] = flags
out['verdict_header'] = dict(date_min='2026-12-02', date_max='2026-12-03', n_days=2, n_games={n: v['n_games'] for n, v in out['pool_info'].items()}, label='TOO SHORT (2 nights); markup fit TOO THIN above 45 legs; payout capped at 780x (assumption)')
json.dump(out, open(f'{SD}/exp180_partA_longticket_results{"_DRYRUN" if DRY else ""}.json', 'w'), indent=1, default=str)
print('done', round(time.time() - t0), 's')
