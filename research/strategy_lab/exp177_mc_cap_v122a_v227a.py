"""Exp 177 parts 2-3: IDEA-227 cap Monte Carlo, V-227a player overlap, V-122a Poisson-binomial. Prereg exp177_PREREG_mc_cap_v122a_v227a.md."""
import json, re, math, itertools, collections, importlib.util, datetime
import numpy as np
from scipy.stats import norm, multivariate_normal
from scipy.optimize import brentq
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; SEED = 227; NSIM = 20000; NA = 200; MAXATT = 2000; TOL = math.log(1.05)
spec = importlib.util.spec_from_file_location('v2', f'{SD}/exp157_floor_tier_score_v2.py'); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
def parse(t):
    p = t.split('-'); ser, game = p[0], p[1]; kind = 'spread' if 'SPREAD' in ser else 'total' if 'TOTAL' in ser else 'ml' if ser.endswith('GAME') else 'prop'
    if kind == 'spread': m = re.match(r'^(.*?)(\d+)$', p[2]); return dict(ser=ser, game=game, kind=kind, subj=m.group(1), line=float(m.group(2)))
    if kind == 'total': return dict(ser=ser, game=game, kind=kind, subj=None, line=float(p[2]))
    if kind == 'ml': return dict(ser=ser, game=game, kind=kind, subj=p[2], line=None)
    return dict(ser=ser, game=game, kind=kind, subj=p[2], line=float(p[3]) if len(p) > 3 and p[3].replace('.', '').isdigit() else None)
def gkey(t, side):
    i = parse(t); return (i['ser'], i['game'], i['subj'], side) if i['kind'] in ('spread', 'total', 'prop') and i['line'] is not None else None
def strict(t, side): l = parse(t)['line']; return l if side == 'yes' else -l
rows = [json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
tk = lambda r: r.get('ticker') or r.get('market_ticker')
T = {}; SET = {}
for r in rows:
    if r.get('event') == 'settlement': SET[tk(r)] = r
    elif r.get('legs') and str(r.get('ts_pt') or r.get('placed_at') or '')[:10] in ('2026-12-01', '2026-12-02', '2026-12-03'): T[tk(r)] = r
out = dict(prereg_sha256=open(f'{SD}/exp177_PREREG_SHA256_parts23.txt').read().split()[0], seed=SEED, nsim=NSIM, n_assign=NA)
asks = collections.defaultdict(list); cals = collections.defaultdict(list)
for r in T.values():
    for l in r['legs']:
        a = v2.ask_of(l)
        if a is not None: asks[l['ticker']].append(a)
        if l.get('cal_use') is not None: cals[l['ticker']].append(l['cal_use'])
ASK = {t: float(np.mean(v)) for t, v in asks.items()}; CAP = {t: min(float(np.mean(cals[t])), ASK[t]) for t in ASK if t in cals}
def tinfo(k, r):
    L = r['legs']; ts = [l['ticker'] for l in L]; night = str(r['ts_pt'])[:10]
    pa = float(np.prod([v2.ask_of(l) for l in L])); pc = float(np.prod([min(l.get('cal_use') if l.get('cal_use') is not None else 1, v2.ask_of(l)) for l in L]))
    return dict(key=k, tag=r.get('tag'), night=night, legs=[(l['ticker'], l['side']) for l in L], high=('high-payout' in str(r.get('label'))) and len(L) >= 3, s=float(r['stake_allin']), m=float(r.get('filled_allin_mult') or 0),
                p_ask_t=pa, p_cap_t=pc, p_cal_receipt=float(r['cal_joint']), won=(bool(SET[k]['won']) if k in SET else None), games=sorted({parse(t)['game'] for t in ts}))
TM = [tinfo(k, r) for k, r in T.items()]
H = [x for x in TM if x['high']]
# ---------------- rho calibration
def rho_for(Rr, p=.90):
    if Rr <= 1.0: return 0.0
    from scipy.integrate import quad
    q = norm.ppf(p)
    f = lambda rho: quad(lambda z: norm.pdf(z) * norm.cdf((q - math.sqrt(rho) * z) / math.sqrt(1 - rho)) ** 2, -10, 10)[0] / p ** 2 - Rr
    if f(.95) < 0: return 0.95   # target ratio unreachable at p=.90 (max ~1.084 at rho .95); capped and flagged in out['rho_capped']
    return float(brentq(f, 1e-9, .95))
VARS = {'primary_R1.005': (rho_for(1.005), True), 'live_R1.061': (rho_for(1.061), True), 'related_R1.137': (rho_for(1.137), True), 'independent': (0.0, False)}
out['rho'] = {k: round(v[0], 4) for k, v in VARS.items()}; out['rho_capped'] = [k for k, v in VARS.items() if v[0] >= .95]
# ---------------- simulation engine
def make_pool(legs):   # legs: list of (ticker, side)
    legs = sorted(set(legs)); gi = {}; grp = {}; gidx = []; grp_idx = []
    for t, sd in legs:
        g = parse(t)['game']; gidx.append(gi.setdefault(g, len(gi)))
        k = gkey(t, sd); grp_idx.append(grp.setdefault(k, len(grp)) if k is not None else -1)
    return legs, np.array(gidx), np.array(grp_idx), len(gi)
def sim(pool, probs, rho, nested, nsim, rng):
    legs, gidx, grp_idx, ng = pool; n = len(legs); p = np.array([probs[l[0]] for l in legs], float); pe = p.copy()
    if nested:
        byg = collections.defaultdict(list)
        for i, (t, sd) in enumerate(legs):
            if grp_idx[i] >= 0: byg[grp_idx[i]].append(i)
        for g, ix in byg.items():
            ix = sorted(ix, key=lambda i: -strict(*legs[i])); run = 0.0
            for i in ix: run = max(run, p[i]); pe[i] = run
    z = rng.standard_normal((nsim, ng)); col = np.arange(n) if not nested else np.where(grp_idx >= 0, grp_idx, 0) * 0
    if nested:
        ngrp = int(grp_idx.max()) + 1 if (grp_idx >= 0).any() else 0; ecol = np.empty(n, int); nxt = ngrp
        for i in range(n):
            if grp_idx[i] >= 0: ecol[i] = grp_idx[i]
            else: ecol[i] = nxt; nxt += 1
        eps = rng.standard_normal((nsim, nxt)); e = eps[:, ecol]
    else: e = rng.standard_normal((nsim, n))
    u = math.sqrt(rho) * z[:, gidx] + math.sqrt(1 - rho) * e
    return u <= norm.ppf(np.clip(pe, 1e-9, 1 - 1e-9))[None, :]
def tickets_hit(hits, pool, tickets_legs):
    ix = {l: i for i, l in enumerate(pool[0])}
    return np.stack([hits[:, [ix[l] for l in L]].all(1) for L in tickets_legs], 1)
def neff(tlegs):
    gs = sorted({parse(t)['game'] for L in tlegs for t, _ in L}); V = np.zeros((len(tlegs), len(gs)))
    for i, L in enumerate(tlegs):
        for t, _ in L: V[i, gs.index(parse(t)['game'])] += 1
    Vn = V / np.linalg.norm(V, axis=1, keepdims=True); ev = np.clip(np.linalg.eigvalsh(Vn @ Vn.T), 0, None); return float(ev.sum() ** 2 / (ev ** 2).sum())
# ---------------- assignments
def assign(night_H, poolmap, K, rng):
    legs = [l for l in poolmap if l[0] in ASK]; res = []
    order = list(range(len(night_H))); rng.shuffle(order); used = collections.Counter(); new = [None] * len(night_H)
    Tg = [sum(-math.log(ASK[t]) for t, _ in x['legs']) for x in night_H]
    for i in order:
        perm = list(rng.permutation(len(legs))); chosen = []; cum = 0.0; grp = set(); gs = set()
        for j in perm:
            t, sd = legs[j]; w = -math.log(ASK[t])
            if w <= 0 or cum + w > Tg[i] + TOL: continue
            g = parse(t)['game']
            if g not in gs and used[g] >= K: continue
            k = gkey(t, sd)
            if k is not None and k in grp: continue
            chosen.append((t, sd)); cum += w; gs.add(g)
            if k is not None: grp.add(k)
            if cum >= Tg[i] - TOL: break
        if cum < Tg[i] - TOL: return None
        for g in gs: used[g] += 1
        new[i] = chosen
    return new
def run_night(night, Hn, rng):
    legs = sorted({l for x in Hn for l in x['legs'] if l[0] in ASK and l[0] in CAP}); pool = make_pool(legs)
    res = dict(n_tickets=len(Hn), pool_legs=len(legs), pool_games=pool[3], stake=round(sum(x['s'] for x in Hn), 2))
    orig = [x['legs'] for x in Hn]; w = np.array([x['m'] * x['s'] for x in Hn]); stake = sum(x['s'] for x in Hn)
    res['actual_N_eff'] = round(neff(orig), 2)
    asg = {}
    for K in (3, 5, 8):
        okl = []; att = 0; arng = np.random.default_rng([SEED, int(night[-2:]), K])
        while len(okl) < NA and att < MAXATT:
            att += 1; a = assign(Hn, {l: 1 for l in legs}, K, arng)
            if a is not None: okl.append(a)
        asg[K] = okl; res[f'K{K}_build'] = dict(attempts=att, successes=len(okl), success_share=round(len(okl) / att, 3), infeasible=len(okl) < 0.2 * att or len(okl) < 20)
        if okl: res[f'K{K}_build'].update(N_eff_mean=round(float(np.mean([neff(a) for a in okl])), 2), games_per_ticket_mean=round(float(np.mean([np.mean([len({parse(t)['game'] for t, _ in L}) for L in a]) for a in okl])), 2),
                                           max_tickets_per_game_mean=round(float(np.mean([max(collections.Counter(g for L in a for g in {parse(t)['game'] for t, _ in L}).values()) for a in okl])), 2))
    capg = collections.defaultdict(lambda: collections.defaultdict(float))
    for (t, sd) in legs:
        k = gkey(t, sd) or ('single', t); g = parse(t)['game']; capg[g][k] = max(capg[g][k], -math.log(ASK[t]))
    cap_sum = sum(sum(v.values()) for v in capg.values()); need = sum(sum(-math.log(ASK[t]) for t, _ in x['legs']) for x in Hn)
    res['capacity_bound'] = dict(sum_target_neg_ln_ask=round(need, 2), per_game_capacity_sum=round(cap_sum, 2), K_min_by_capacity=round(need / cap_sum, 2), note='feasibility needs K >= this (one leg per nested group per ticket-game); a lower bound, real K needed is higher')
    res['actual_max_tickets_per_game'] = max(collections.Counter(g for L in orig for g in {parse(t)['game'] for t, _ in L}).values())
    for vn, (rho, nested) in VARS.items():
        for meas, probs in (('cal_cap', CAP), ('ask', ASK)):
            rr = np.random.default_rng([SEED, 1, int(night[-2:])])
            hits = sim(pool, probs, rho, nested, NSIM, rr)
            th = tickets_hit(hits, pool, orig); P0 = float(th.any(1).mean()); E0 = float((th * w).sum(1).mean())
            block = dict(actual=dict(P_ge1=round(P0, 5), exp_payout=round(E0, 3), EV_per_dollar=round(E0 / stake, 4)))
            for K, okl in asg.items():
                if not okl: block[f'K{K}'] = None; continue
                pr = []; er = []; pk = []
                for a in okl:
                    t_ = tickets_hit(hits, pool, a); p_ = float(t_.any(1).mean()); e_ = float((t_ * w).sum(1).mean()); pk.append(p_); pr.append(p_ / P0 if P0 > 0 else float('nan')); er.append(e_ / E0 if E0 > 0 else float('nan'))
                q = lambda x, p: round(float(np.nanpercentile(x, p)), 3)
                block[f'K{K}'] = dict(n_assign=len(okl), P_ge1_median=round(float(np.median(pk)), 5), P_ratio_median=q(pr, 50), P_ratio_5_95=[q(pr, 5), q(pr, 95)], payout_ratio_median=q(er, 50), payout_ratio_5_95=[q(er, 5), q(er, 95)],
                                      EV_per_dollar_median=round(float(np.median(er)) * E0 / stake, 4))
            res.setdefault('variants', {}).setdefault(vn, {})[meas] = block
    return res
rng = np.random.default_rng(SEED); part2 = {}
for night in ('2026-12-01', '2026-12-02', '2026-12-03'):
    Hn = [x for x in H if x['night'] == night]
    if night == '2026-12-01': part2[night] = dict(n_tickets=len(Hn), note='3 tickets: shown only in the actual-ladder P(>=1) via part3; not in the cap pass rule (too thin)'); continue
    nds = sorted({gdate for gdate in [g[:7] for x in Hn for g in x['games']]}); ng = len({g for x in Hn for g in x['games']})
    part2[night] = run_night(night, Hn, rng) | dict(date_min=night, date_max=night, n_days=1, n_games=ng)
# pass rule
pr = {}
for K in (3, 5, 8):
    cells = []
    for night in ('2026-12-02', '2026-12-03'):
        for meas in ('cal_cap', 'ask'):
            c = part2[night]['variants']['primary_R1.005'][meas].get(f'K{K}'); inf = part2[night].get(f'K{K}_build', {}).get('infeasible', True)
            cells.append(dict(night=night, meas=meas, infeasible=inf, P_ratio=None if c is None else c['P_ratio_median'], payout_ratio=None if c is None else c['payout_ratio_median'],
                              ok=(c is not None and not inf and c['P_ratio_median'] >= 1.3 and 0.95 <= c['payout_ratio_median'] <= 1.05)))
    pr[f'K{K}'] = dict(cells=cells, PASS=all(c['ok'] for c in cells))
out['part2_idea227'] = part2; out['part2_pass_rule_primary'] = pr
# V-227a
va = {}
for night in ('2026-12-01', '2026-12-02', '2026-12-03'):
    Hn = [x for x in H if x['night'] == night]; pl = [set(parse(t)['subj'] for t, _ in x['legs'] if parse(t)['kind'] == 'prop') for x in Hn]
    cnt = collections.Counter(p for s in pl for p in s); share = sum(1 for i, s in enumerate(pl) if any(s & pl[j] for j in range(len(pl)) if j != i)) / len(pl)
    jac = [len(a & b) / len(a | b) for a, b in itertools.combinations(pl, 2) if a | b]
    va[night] = dict(n_tickets=len(Hn), n_players=len(cnt), tickets_per_player_mean=round(float(np.mean(list(cnt.values()))), 2) if cnt else None, max_tickets_one_player=max(cnt.values()) if cnt else 0, share_tickets_sharing_a_player=round(share, 3),
                     mean_pairwise_jaccard=round(float(np.mean(jac)), 3) if jac else None, top5=cnt.most_common(5), tickets_with_zero_players=sum(1 for s in pl if not s))
out['part_V227a_player_overlap'] = va
# ---------------- V-122a
def pb_dist(ps):
    d = np.array([1.0]); 
    for p in ps: d = np.convolve(d, [1 - p, p])
    return d
v122 = {}
for popname, S in (('H_only_50', H), ('all_54', [x for x in TM if x['won'] is not None]), ('non_H_4_forced_and_QDa', [x for x in TM if x['won'] is not None and not x['high']])):
    S = [x for x in S if x['won'] is not None]; obs = sum(x['won'] for x in S); r_ = dict(n_tickets=len(S), observed_hits=int(obs), settled_nights=sorted({x['night'] for x in S}), won_tags=[x['tag'] for x in S if x['won']])
    r_['n_games'] = len({g for x in S for g in x['games']}); r_['date_min'] = min(x['night'] for x in S); r_['date_max'] = max(x['night'] for x in S); r_['n_days'] = len({x['night'] for x in S})
    for nm, key in (('ask_joint', 'p_ask_t'), ('cal_cap', 'p_cap_t'), ('cal_joint_receipt', 'p_cal_receipt')):
        ps = [min(x[key], 1.0) for x in S]; d = pb_dist(ps)
        r_[nm] = dict(expected_hits=round(sum(ps), 4), P_X_eq_0=round(float(d[0]), 4), P_X_le_obs=round(float(d[:obs + 1].sum()), 4), P_X_ge_obs=round(float(d[obs:].sum()), 4))
    clus = {}
    for vn, (rho, nested) in VARS.items():
        for meas, probs in (('ask', ASK), ('cal_cap', CAP)):
            dist = np.array([1.0])
            for night in sorted({x['night'] for x in S}):
                Sn = [x for x in S if x['night'] == night]; legs = sorted({l for x in Sn for l in x['legs'] if l[0] in ASK and l[0] in CAP}); pool = make_pool(legs)
                hits = sim(pool, probs, rho, nested, NSIM, np.random.default_rng([SEED, 2, int(night[-2:])])); th = tickets_hit(hits, pool, [x['legs'] for x in Sn]); cntn = th.sum(1)
                dn = np.bincount(cntn, minlength=len(Sn) + 1) / NSIM; dist = np.convolve(dist, dn)
            clus[f'{vn}|{meas}'] = dict(P_X_eq_0=round(float(dist[0]), 4), P_X_le_obs=round(float(dist[:obs + 1].sum()), 4), P_X_ge_obs=round(float(dist[obs:].sum()), 4), expected_hits=round(float((dist * np.arange(len(dist))).sum()), 4))
    r_['clustered_sim'] = clus; v122[popname] = r_
out['part3_V122a'] = v122
json.dump(out, open(f'{SD}/exp177_mc_cap_v122a_v227a_results.json', 'w'), indent=1, default=str); print('done')
