"""Exp 179: IDEA-229 / V-229a per-leg share cap on the ladder: actual vs random greedy vs simulated annealing. Prereg exp179_PREREG_idea229_v229a_v122b.md (hashed in exp179_PREREG_SHA256.txt).
Read-only on receipts. Data/engine definitions come from the prefix of exp177_mc_cap_v122a_v227a.py (hashed)."""
import os, sys, json, math, collections, time
import numpy as np
SD = '/workspace/master-betting/research/strategy_lab'
DRY = os.environ.get('EXP179_DRY') == '1'
src = open(f'{SD}/exp177_mc_cap_v122a_v227a.py').read(); ns = {'__name__': 'e177prefix'}
exec(compile(src[:src.index('# ---------------- assignments')], 'e177prefix', 'exec'), ns)
parse, gkey, strict, ASK, CAP, TM, H, VARS, make_pool, sim, neff = (ns[k] for k in ('parse', 'gkey', 'strict', 'ASK', 'CAP', 'TM', 'H', 'VARS', 'make_pool', 'sim', 'neff'))
RHO = VARS['primary_R1.005'][0]
TOL = math.log(1.05); FLOOR = .80; NSIM_EVAL = 20000 if not DRY else 2000; NTRAIN = 6000 if not DRY else 1000
NB = 100 if not DRY else 5; MAXATT = 2000 if not DRY else 200; ITERS = 30000 if not DRY else 800; NREST = 5 if not DRY else 2
T0, T1 = .01, .0002
res = dict(prereg_sha256=open(f'{SD}/exp179_PREREG_SHA256_prereg_only.txt').read().split()[0], rho=RHO, DRY=DRY, floor=FLOOR, tol=TOL, nsim_eval=NSIM_EVAL, ntrain=NTRAIN, n_builds=NB, iters=ITERS, restarts=NREST, nights={})
def prep(night):
    Hn = [x for x in H if x['night'] == night]
    legs = sorted({l for x in Hn for l in x['legs'] if l[0] in ASK and l[0] in CAP}); pool = make_pool(legs); L = pool[0]; ix = {l: i for i, l in enumerate(L)}
    info = [parse(t) for t, _ in L]
    d = dict(Hn=Hn, pool=pool, L=L, ix=ix, n=len(L), N=len(Hn), w=np.array([-math.log(ASK[t]) for t, _ in L]), elig=[i for i, (t, _) in enumerate(L) if float(np.mean(ns['cals'][t])) >= FLOOR], cu=[float(np.mean(ns['cals'][t])) for t, _ in L],
             game=[i_['game'] for i_ in info], info=info, side=[sd for _, sd in L],
             pay=np.array([x['m'] * x['s'] for x in Hn]), stake=sum(x['s'] for x in Hn), tgt=[sum(-math.log(ASK[t]) for t, _ in x['legs']) for x in Hn],
             act=[[ix[l] for l in x['legs']] for x in Hn])
    d['base'] = [(i_['ser'], i_['game'], i_['subj']) for i_ in info]; d['gk'] = [gkey(t, sd) for t, sd in L]
    d['sg'] = [i_['kind'] in ('spread', 'ml') for i_ in info]
    return d
def compat(d, cand, others):
    """cand index vs list of other leg indices on the same ticket"""
    for o in others:
        if d['game'][o] != d['game'][cand]: continue
        if d['gk'][cand] is not None and d['gk'][cand] == d['gk'][o]: return False
        if d['sg'][cand] and d['sg'][o] and (d['info'][cand]['subj'] != d['info'][o]['subj'] or d['info'][cand]['kind'] != d['info'][o]['kind']): return False
        if d['base'][cand] == d['base'][o] and d['side'][cand] != d['side'][o]:
            a, b = (cand, o) if d['side'][cand] == 'yes' else (o, cand)   # a = YES leg, b = NO leg; need yes line < no line
            la, lb = d['info'][a]['line'], d['info'][b]['line']
            if la is None or lb is None or lb <= la: return False
    return True
def greedy(d, capN, rng, el=None):
    used = collections.Counter(); new = [None] * d['N']; order = list(range(d['N'])); rng.shuffle(order); el = el or d['elig']
    for i in order:
        perm = list(rng.permutation(len(el))); chosen = []; cum = 0.0; T_ = d['tgt'][i]
        for j in perm:
            c = el[j]; w = d['w'][c]
            if w <= 0 or cum + w > T_ + TOL or used[c] >= capN: continue
            if not compat(d, c, chosen): continue
            chosen.append(c); cum += w
            if cum >= T_ - TOL: break
        if cum < T_ - TOL: return None
        for c in chosen: used[c] += 1
        new[i] = chosen
    return new
def hits_mat(d, probs, rho, nested, nsim, seed):
    return sim(d['pool'], probs, rho, nested, nsim, np.random.default_rng(seed))
def th_of(hits, tick): return np.stack([hits[:, ix_].all(1) for ix_ in tick], 1)
def sa(d, capN, obj, train_hits, init, seed, el=None):
    rng = np.random.default_rng(seed); HT = np.ascontiguousarray(train_hits.T); tick = [list(x) for x in init]; N = d['N']
    cum = [sum(d['w'][c] for c in tk) for tk in tick]; used = collections.Counter(c for tk in tick for c in tk)
    hv = [HT[tk].all(0) for tk in tick]; cnt = np.sum(hv, axis=0).astype(np.int16); Pi = np.array([h.mean() for h in hv]); stake = d['stake']; pay = d['pay']
    ev0 = float((pay * Pi).sum() / stake)
    score = (lambda cnt, Pi: float((cnt > 0).mean())) if obj == 'O1' else (lambda cnt, Pi: float((pay * Pi).sum() / stake) / ev0)
    cur = score(cnt, Pi); best = cur; best_tick = [list(t) for t in tick]; el = el or d['elig']; acc = 0
    for it in range(ITERS):
        temp = T0 * (T1 / T0) ** (it / max(1, ITERS - 1))
        i = int(rng.integers(N)); pos = int(rng.integers(len(tick[i]))); old = tick[i][pos]; c = el[int(rng.integers(len(el)))]
        if c == old or c in tick[i] or used[c] >= capN: continue
        nc = cum[i] - d['w'][old] + d['w'][c]
        if abs(nc - d['tgt'][i]) > TOL: continue
        others = tick[i][:pos] + tick[i][pos + 1:]
        if not compat(d, c, others): continue
        nt = others + [c]; h2 = HT[nt].all(0); cnt2 = cnt - hv[i] + h2; P2 = Pi.copy(); P2[i] = h2.mean(); new = score(cnt2, P2)
        if new >= cur or rng.random() < math.exp((new - cur) / temp):
            tick[i] = nt; cum[i] = nc; used[old] -= 1; used[c] += 1; hv[i] = h2; cnt = cnt2; Pi = P2; cur = new; acc += 1
            if cur > best: best = cur; best_tick = [list(t) for t in tick]
    return best_tick, best, cur, acc
def metrics(d, tick, hits_by):
    tl = [[d['L'][c] for c in tk] for tk in tick]; cnt = collections.Counter(c for tk in tick for c in set(tk)); N = d['N']; out = {}
    for m, h in hits_by.items():
        th = th_of(h, tick); P = float(th.any(1).mean()); E = float((th * d['pay']).sum(1).mean())
        out[m] = dict(P_ge1=round(P, 5), exp_payout=round(E, 3), EV_per_dollar=round(E / d['stake'], 4))
    gc = collections.Counter(g for tk in tick for g in {d['game'][c] for c in tk}); pc = collections.Counter()
    for tk in tick:
        for p_ in {d['info'][c]['subj'] for c in tk if d['info'][c]['kind'] == 'prop'}: pc[p_] += 1
    mx = max(cnt.values()); mxs = max(cnt.values()) / N
    out['max_shared_leg_fraction'] = round(mxs, 4); out['max_tickets_one_leg'] = mx
    out['n_legs_over_0.5'] = sum(1 for v in cnt.values() if v / N > .5); out['n_legs_over_0.33'] = sum(1 for v in cnt.values() if v / N > .33)
    out['largest_excess_over_cap_0.5'] = max(0, mx - int(.5 * N + 1e-9)); out['largest_excess_over_cap_0.33'] = max(0, mx - int(.33 * N + 1e-9))
    out['effective_n_bets'] = round(neff(tl), 2); out['games_per_ticket_mean'] = round(float(np.mean([len({d['game'][c] for c in tk}) for tk in tick])), 2)
    out['max_tickets_in_one_game'] = max(gc.values()); out['busiest_game_share'] = round(max(gc.values()) / N, 3); out['max_player_share'] = round(max(pc.values()) / N, 3) if pc else None
    out['legs_per_ticket_mean'] = round(float(np.mean([len(tk) for tk in tick])), 1); out['legs_below_floor_.80'] = sum(1 for tk in tick for c in tk if d['cu'][c] < FLOOR)
    return out
def q(x, p): return round(float(np.nanpercentile(x, p)), 4)
for night in ('2026-12-02', '2026-12-03'):
    t_start = time.time(); d = prep(night); nr = dict(n_tickets=d['N'], pool_legs=d['n'], eligible_legs=len(d['elig']), pool_games=len(set(d['game'])), stake=round(d['stake'], 2), date_min=night, date_max=night, n_days=1, n_games=len(set(d['game'])))
    nr['actual_legs_below_floor_cal_use'] = sum(1 for tk in d['act'] for c in tk if d['cu'][c] < FLOOR)
    nr['actual_leg_slots'] = sum(len(tk) for tk in d['act'])
    eval_seed = [179, 1, int(night[-2:])]
    hits = {'cal_cap': hits_mat(d, CAP, RHO, True, NSIM_EVAL, eval_seed), 'ask': hits_mat(d, ASK, RHO, True, NSIM_EVAL, eval_seed)}
    hits_ind = hits_mat(d, CAP, 0.0, False, NSIM_EVAL, eval_seed)
    nr['actual'] = metrics(d, d['act'], hits); nr['actual']['independent_cal_cap'] = {k: v for k, v in metrics(d, d['act'], {'x': hits_ind})['x'].items()}
    # all filled tickets that night (descriptive)
    allT = [x for x in TM if x['night'] == night]; cntall = collections.Counter(l for x in allT for l in set(x['legs'])); nr['actual_all_filled_tickets'] = dict(n=len(allT), max_shared_leg_fraction=round(max(cntall.values()) / len(allT), 4), n_legs_over_half=sum(1 for v in cntall.values() if v / len(allT) > .5))
    train = hits_mat(d, CAP, RHO, True, NTRAIN, [179, 3, int(night[-2:])])
    for cap in (0.5, 0.33):
        capN = int(cap * d['N'] + 1e-9); blk = dict(cap=cap, cap_tickets_per_leg=capN)
        rng = np.random.default_rng([179, 2, int(night[-2:]), int(cap * 100)]); okl = []; att = 0
        while len(okl) < NB and att < MAXATT:
            att += 1; a = greedy(d, capN, rng)
            if a is not None: okl.append(a)
        blk['b_build'] = dict(attempts=att, successes=len(okl), infeasible=len(okl) == 0)
        if okl:
            ms = [metrics(d, a, hits) for a in okl]
            P0 = nr['actual']['cal_cap']['P_ge1']; E0 = nr['actual']['cal_cap']['exp_payout']; P0a = nr['actual']['ask']['P_ge1']; E0a = nr['actual']['ask']['exp_payout']
            for m, (Pb, Eb) in (('cal_cap', (P0, E0)), ('ask', (P0a, E0a))):
                pr = [x[m]['P_ge1'] / Pb for x in ms]; er = [x[m]['exp_payout'] / Eb for x in ms]
                blk[f'b_{m}'] = dict(P_ge1_median=q([x[m]['P_ge1'] for x in ms], 50), P_ratio_median=q(pr, 50), P_ratio_5_95=[q(pr, 5), q(pr, 95)], payout_ratio_median=q(er, 50), payout_ratio_5_95=[q(er, 5), q(er, 95)], EV_per_dollar_median=q([x[m]['EV_per_dollar'] for x in ms], 50))
            blk['b_structure_median'] = {k: q([x[k] for x in ms], 50) for k in ('max_shared_leg_fraction', 'effective_n_bets', 'games_per_ticket_mean', 'max_tickets_in_one_game', 'busiest_game_share', 'max_player_share', 'legs_per_ticket_mean')}
            for obj in ('O1', 'O2'):
                runs = []
                for rs in range(NREST):
                    bt, bs, cs, acc = sa(d, capN, obj, train, okl[0], [179, 4, int(night[-2:]), int(cap * 100), 1 if obj == 'O1' else 2, rs]); runs.append((bs, bt, cs, acc))
                bs, bt, cs, acc = max(runs, key=lambda r: r[0]); mm = metrics(d, bt, hits)
                mm['train_objective_best'] = round(bs, 5); mm['train_objective_restarts'] = [round(r[0], 5) for r in runs]; mm['accept_moves_best_run'] = acc
                mm['independent_cal_cap'] = metrics(d, bt, {'x': hits_ind})['x']
                for m, (Pb, Eb) in (('cal_cap', (P0, E0)), ('ask', (P0a, E0a))):
                    mm[f'{m}_P_ratio'] = round(mm[m]['P_ge1'] / Pb, 4); mm[f'{m}_payout_ratio'] = round(mm[m]['exp_payout'] / Eb, 4)
                    mm[f'{m}_cost_dollars_expected_payout'] = round(Eb - mm[m]['exp_payout'], 3); mm[f'{m}_P_change_points'] = round(100 * (mm[m]['P_ge1'] - Pb), 2)
                blk[f'c_{obj}'] = mm
        if cap == 0.5:
            allel = list(range(d['n'])); rng2 = np.random.default_rng([179, 5, int(night[-2:])]); ok2 = []; att2 = 0
            while len(ok2) < max(5, NB // 4) and att2 < MAXATT:
                att2 += 1; a = greedy(d, capN, rng2, allel)
                if a is not None: ok2.append(a)
            nf = dict(b_build=dict(attempts=att2, successes=len(ok2)))
            if ok2:
                runs = [sa(d, capN, 'O1', train, ok2[0], [179, 6, int(night[-2:]), rs], allel) for rs in range(NREST)]
                bt, bs, cs, acc = max(runs, key=lambda r: r[1])
                mm = metrics(d, bt, hits); nf['c_O1_nofloor'] = mm | dict(cal_cap_P_ratio=round(mm['cal_cap']['P_ge1'] / nr['actual']['cal_cap']['P_ge1'], 4), cal_cap_payout_ratio=round(mm['cal_cap']['exp_payout'] / nr['actual']['cal_cap']['exp_payout'], 4), train_objective_best=round(bs, 5))
            blk['nofloor_sensitivity'] = nf
        nr[f'cap_{cap}'] = blk
    res['nights'][night] = nr; print(night, 'done', round(time.time() - t_start), 's', flush=True)
def passes(cap):
    cells = []
    for night, nr in res['nights'].items():
        c = nr.get(f'cap_{cap}', {}).get('c_O1')
        if c is None: cells.append(dict(night=night, built=False, ok=False)); continue
        ok = c['max_shared_leg_fraction'] <= cap + 1e-9 and c['cal_cap_P_ratio'] >= 1.0 and c['cal_cap_payout_ratio'] >= 0.95
        cells.append(dict(night=night, built=True, max_shared=c['max_shared_leg_fraction'], P_ratio=c['cal_cap_P_ratio'], payout_ratio=c['cal_cap_payout_ratio'], ok=ok))
    return dict(cells=cells, PASS=all(x['ok'] for x in cells))
res['pass_rule_cap_0.5'] = passes(0.5); res['pass_rule_cap_0.33_descriptive'] = passes(0.33)
res['verdict_header'] = dict(date_min='2026-12-02', date_max='2026-12-03', n_days=2, n_games={n: nr['n_games'] for n, nr in res['nights'].items()}, label='TOO SHORT (2 nights); correlation input: historical R_h primary')
json.dump(res, open(f'{SD}/exp179_idea229_cap_sa_results{"_DRYRUN" if DRY else ""}.json', 'w'), indent=1)
print('PASS cap0.5:', res['pass_rule_cap_0.5']['PASS'], '| cap0.33:', res['pass_rule_cap_0.33_descriptive']['PASS'])
