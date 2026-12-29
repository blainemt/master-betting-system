"""Exp 184 Part A: IDEA-237 typed-rho rescore of V-176a and Exp 180 EV cells. Spec exp184_SPEC_exploratory.md (hashed first). Read-only; no network."""
import os, sys, json, math, collections, time, shutil, ast
import numpy as np
from scipy.special import logsumexp
from scipy.stats import norm
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; sys.path.insert(0, SD); sys.path.insert(0, R)
import exp184_typed_rho as TR
B = 4000; SEED = 237; rng = np.random.default_rng(SEED); T0 = time.time()
out = dict(spec_sha256=open(f'{SD}/exp184_SHA256_spec.txt').read().split()[0], seed=SEED, B=B, mr_commits=['2871b6465', '409a983ab', '50356d381'], rho_set=dict(SP={'-'.join(sorted(k)): v for k, v in TR.SP.items()}, SP_fallback=TR.SP_FALLBACK, TM_S=TR.TM_S, TM_D=TR.TM_D, OP_S=TR.OP_S, OP_D=TR.OP_D, OLD=TR.OLD))

# ---------------- Exp 180 prefix (Pool, build, evaluate, mu_at) ----------------
src = open(f'{SD}/exp180_partA_longticket.py').read()
# exec through evaluate + SATEMP but stop before the cells loop
cut = src.index("t0 = time.time(); out['cells']")
ns = {'__name__': 'e180prefix'}
exec(compile(src[:cut], 'e180prefix', 'exec'), ns)
Pool, build, evaluate, mu_at, TM, parse, fam = (ns[k] for k in ('Pool', 'build', 'evaluate', 'mu_at', 'TM', 'parse', 'fam'))
SAT = ns['SAT']; LEVELS = ('lo', 'point', 'hi')

def pvec(P, tick, m):
    return np.array([float(P.p[m][i]) for i in tick])

def ticket_items(P, tick):
    return [(TR.parse_leg(P.L[i][0], P.L[i][1]), i) for i in tick]

def pall_ticket(P, tick, m, flat=False):
    items = ticket_items(P, tick)
    def p_of(i): return float(P.p[m][i])
    p, meta = TR.pall_game_groups(items, p_of, flat=flat, seed=SEED)
    return p, meta

def flat_analytic(P, tick, m):
    return math.exp(P.logP(tick, m))

# identity-gate helper
stored = json.load(open(f'{SD}/exp180_partA_longticket_results.json'))

def rebuild(key, E, n, M, lv, seed, P, sel='cal_cap'):
    T = math.log(M * mu_at(n, lv)); tick, st = build(P, E, n, T, seed, sel)
    rec = stored['cells'][key]
    ident = dict(status_build=st, stored=dict(F=rec.get('F'), games=rec.get('games'), max_legs_one_game=rec.get('max_legs_one_game'), P_cal_cap=rec.get('P_cal_cap'), EV_cal_cap=rec.get('EV_per_$1_cal_cap'), EV_ask=rec.get('EV_per_$1_ask')))
    if not tick: ident['passed']=False; ident['reason'] = st; return None, ident
    ev = evaluate(P, tick, M)
    pflat_a = ev['P_cal_cap']; pflat_stored = rec['P_cal_cap']
    rel = abs(pflat_a - pflat_stored) / max(pflat_stored, 1e-15)
    ok = (ev['F'] == rec['F'] and ev['games'] == rec['games'] and ev['max_legs_one_game'] == rec['max_legs_one_game'] and rel <= 0.02)
    # also check my Φ_R flat vs analytic
    p_num, meta_f = pall_ticket(P, tick, 'cal_cap', flat=True)
    match_flat = abs(p_num - pflat_a) / max(pflat_a, 1e-15) <= 0.02 or abs(p_num - pflat_a) <= 1e-6
    ident.update(rebuilt=dict(F=ev['F'], games=ev['games'], max_legs_one_game=ev['max_legs_one_game'], P_cal_cap_analytic=pflat_a, P_cal_cap_PhiR_flat=round(p_num, 8)), rel_P_vs_stored=round(rel, 5), PhiR_flat_vs_analytic_rel=round(abs(p_num - pflat_a) / max(pflat_a, 1e-15), 5), pass_identity=ok, pass_flat_check=match_flat, passed=bool(ok and match_flat))
    if not ident.get('passed'): return tick, ident
    d = dict(n=n, M=M, F=ev['F'], games=ev['games'], max_legs_one_game=ev['max_legs_one_game'], pay=min(M, SAT), mu0=round(mu_at(n, lv), 3))
    d['leg_tickers'] = [P.L[i][0] for i in tick]
    d['n_nba_prop'] = sum(TR.parse_leg(P.L[i][0])['nba'] for i in tick); d['n_non_nba'] = n - d['n_nba_prop']
    byg = collections.Counter(P.game[i] for i in tick); d['legs_per_game'] = dict(sorted(byg.items(), key=lambda x: -x[1])[:8])
    for m in ('cal_cap', 'ask'):
        p_ind = float(np.prod(pvec(P, tick, m)))
        p_flat = flat_analytic(P, tick, m)
        p_typ, meta = pall_ticket(P, tick, m, flat=False)
        pay = min(M, SAT)
        d[m] = dict(P_ind=float(f'{p_ind:.4g}'), P_flat=float(f'{p_flat:.4g}'), P_typed=float(f'{p_typ:.4g}'),
                    EV_ind=round(pay * p_ind, 4), EV_flat=round(pay * p_flat, 4), EV_typed=round(pay * p_typ, 4),
                    meta=meta)
    d['identity'] = ident
    return tick, d

print('prefix ready', round(time.time() - T0), flush=True)
# ----- rebuild needed Dec 2 cells
P2 = Pool('2026-12-02'); E80 = [i for i in range(P2.n) if P2.cu[i] >= .80]
cells = {}
wanted = [
    ('main|2026-12-02|.80 (PRIMARY)|750|45|point', E80, 45, 750, 'point', [180, 1, 2, 80, 750, 45, LEVELS.index('point')], 'PRIMARY best cell'),
    ('main|2026-12-02|.80 (PRIMARY)|750|30|point', E80, 30, 750, 'point', [180, 1, 2, 80, 750, 30, LEVELS.index('point')], '90-vs-30 30-leg'),
    ('main|2026-12-02|.80 (PRIMARY)|750|90|point', E80, 90, 750, 'point', [180, 1, 2, 80, 750, 90, LEVELS.index('point')], '90-vs-30 90-leg'),
]
E_nba = [i for i in range(P2.n) if P2.cu[i] >= .80 and P2.fam[i] == 'NBA props']
wanted.append(('V231a|2026-12-02|NBA props|750|45|point', E_nba, 45, 750, 'point', [180, 2, 2, len('NBA props'), 750, 45], 'extra stacked NBA-only (labelled)'))
for key, E, n, M, lv, seed, lab in wanted:
    print('rebuild', key, flush=True)
    tick, d = rebuild(key, E, n, M, lv, seed, P2)
    if isinstance(d, dict) and 'cal_cap' in d:
        d['label'] = lab; cells[key] = d
        print('  OK', d['F'], d['games'], d['max_legs_one_game'], d['cal_cap'], flush=True)
    else:
        cells[key] = dict(label=lab, identity=d); print('  FAIL', d, flush=True)
out['A2_cells'] = cells
# 90 vs 30
c30, c90 = cells.get('main|2026-12-02|.80 (PRIMARY)|750|30|point'), cells.get('main|2026-12-02|.80 (PRIMARY)|750|90|point')
cmp = {}
if c30 and c90 and 'cal_cap' in c30 and 'cal_cap' in c90:
    for meas in ('cal_cap', 'ask'):
        ev30, ev90 = c30[meas]['EV_typed'], c90[meas]['EV_typed']
        ev30f, ev90f = c30[meas]['EV_flat'], c90[meas]['EV_flat']
        cmp[meas] = dict(EV_30_flat=ev30f, EV_90_flat=ev90f, ratio_flat=round(ev90f / ev30f, 3) if ev30f else None,
                         EV_30_typed=ev30, EV_90_typed=ev90, ratio_typed=round(ev90 / ev30, 3) if ev30 else None,
                         stored_flat_ratio=stored['flag_90_vs_30']['2026-12-02|750'][meas]['ratio_90_over_30'])
out['A2_90_vs_30'] = cmp
prim = cells.get('main|2026-12-02|.80 (PRIMARY)|750|45|point')
out['A2_survives'] = dict(primary_cell='main|2026-12-02|.80 (PRIMARY)|750|45|point',
                          flat_EV_cal_cap=prim['cal_cap']['EV_flat'] if prim and 'cal_cap' in prim else None,
                          typed_EV_cal_cap=prim['cal_cap']['EV_typed'] if prim and 'cal_cap' in prim else None,
                          typed_EV_ask=prim['ask']['EV_typed'] if prim and 'ask' in prim else None,
                          survives_typed_EV_cal_cap_gt_1=bool(prim and 'cal_cap' in prim and prim['cal_cap']['EV_typed'] > 1),
                          date_min='2026-12-02', date_max='2026-12-02', n_days=1, label='TOO SHORT (1 night)')
print('A2 done', out['A2_survives'], flush=True)

# ---------------- A1 V-176a rescore ----------------
src182 = open(f'{SD}/exp182_partC_samegame.py').read()
# reuse Pool path: exec exp180 prefix already done; rebuild like exp182
LR = json.load(open(f'{SD}/exp180_leg_results.json'))['legs']
rows = [json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
corr = {r['corrects_ref_id']: r for r in rows if r.get('event') == 'missed_legs_final_regrade' and r.get('graded_complete') in (True, 'True')}
# ticker-keyed as well
corr_t = {c['ticker']: c for c in corr.values()}
TMg = [x for x in TM if x['key'] in corr_t]
NBA_SER = ('KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT')
pools = {n: Pool(n) for n in sorted({x['night'] for x in TMg})}
graded_legs = {l for x in TMg for l in x['legs']}

def sets_for_182(P, k, nsamp=2000, seed=0):
    r = np.random.default_rng(seed); byg = collections.defaultdict(list)
    for i, l in enumerate(P.L):
        if l in graded_legs and l[0].split('-')[0] in NBA_SER and P.info[i]['kind'] == 'prop' and l[0] in LR and LR[l[0]]['result'] in ('yes', 'no'):
            byg[P.game[i]].append(i)
    res = {}
    for g, E in byg.items():
        if len(E) < k: continue
        subs = []
        for _ in range(nsamp):
            o = list(r.permutation(E)); ch = []
            for c in o:
                if P.compat(int(c), ch): ch.append(int(c))
                if len(ch) == k: break
            if len(ch) == k: subs.append(ch)
        if len(subs) < 50: continue
        res[(P.night, g)] = (P, subs)
    return res

def game_latent_draws(P, E, m, nsim=100000, seed=SEED):
    """One copula draw for all pool legs in a game; returns (nsim x |E|) of I(Z<=z)."""
    items = ticket_items(P, E); legs=[a for a,_ in items]
    R,_=TR.corr(legs, flat=False); ps=np.clip(pvec(P, E, m),1e-9,1-1e-9); z=norm.ppf(ps); k=len(E)
    rng_=np.random.default_rng(seed + TR.hash_game(P.game[E[0]] if E else 0))
    try: L=np.linalg.cholesky(R+1e-12*np.eye(k))
    except np.linalg.LinAlgError: L=np.linalg.cholesky(TR.nearest_psd(R)+1e-10*np.eye(k))
    x=rng_.standard_normal((nsim,k)) @ L.T
    return (x<=z[None,:])

def score_subs(P, subs, k):
    E_used=sorted({i for s in subs for i in s}); pos={i:j for j,i in enumerate(E_used)}
    hit_draw={m: game_latent_draws(P, E_used, m) for m in ('ask','cal_cap')}
    rows = []
    for s in subs:
        hit = np.array([int(LR[P.L[i][0]]['result'] == P.L[i][1]) for i in s]); obs = int(hit.all())
        rec = {'obs': obs, 'mean_leg_hit': float(hit.mean())}
        ix=np.array([pos[i] for i in s])
        for m, name in (('ask', 'ask'), ('cal_cap', 'cal_cap')):
            rec[f'ind_{name}'] = float(np.prod(pvec(P, s, m)))
            rec[f'flat_{name}'] = math.exp(P.logP(s, m))
            rec[f'typed_{name}'] = float(hit_draw[m][:,ix].all(1).mean())
            rec[f'meta_{name}'] = dict(n_old_pairs=0)
        rows.append(rec)
    # per-game means
    d = {k_: float(np.mean([r[k_] for r in rows])) for k_ in ('obs', 'ind_ask', 'ind_cal_cap', 'flat_ask', 'flat_cal_cap', 'typed_ask', 'typed_cal_cap', 'mean_leg_hit')}
    d['n_subsets'] = len(rows); d['n_legs_pool'] = None
    # log score typed-flat, mean over subsets (clip)
    def ll(p, y):
        p = min(max(p, 1e-12), 1 - 1e-12); return y * math.log(p) + (1 - y) * math.log(1 - p)
    d['ll_typed_minus_flat_ask'] = float(np.mean([ll(r['typed_ask'], r['obs']) - ll(r['flat_ask'], r['obs']) for r in rows]))
    d['ll_typed_minus_flat_cal_cap'] = float(np.mean([ll(r['typed_cal_cap'], r['obs']) - ll(r['flat_cal_cap'], r['obs']) for r in rows]))
    d['n_old_pairs'] = int(np.mean([r['meta_ask']['n_old_pairs'] for r in rows]))
    return d

A1 = {}
for k in (5, 10):
    res = {}
    for n, P in pools.items(): res.update({kg: score_subs(P, subs, k) | dict(n_legs_pool=None) for kg, (P, subs) in sets_for_182(P, k, seed=k).items()})
    ks = list(res)
    names = ('obs', 'ind_ask', 'ind_cal_cap', 'flat_ask', 'flat_cal_cap', 'typed_ask', 'typed_cal_cap', 'mean_leg_hit', 'll_typed_minus_flat_ask', 'll_typed_minus_flat_cal_cap')
    A = np.array([[res[kg][nm] for nm in names] for kg in ks]); pt = A.mean(0); bs = np.array([A[rng.integers(len(ks), size=len(ks))].mean(0) for _ in range(B)])
    d = {nm: dict(mean=round(float(pt[i]), 4), CI95=[round(float(np.percentile(bs[:, i], 2.5)), 4), round(float(np.percentile(bs[:, i], 97.5)), 4)]) for i, nm in enumerate(names)}
    for pred in ('ind_ask', 'ind_cal_cap', 'flat_ask', 'flat_cal_cap', 'typed_ask', 'typed_cal_cap'):
        i = names.index(pred); rat = bs[:, 0] / np.maximum(bs[:, i], 1e-12)
        d['ratio_obs_over_' + pred] = dict(point=round(float(pt[0] / pt[i]), 3), CI95=[round(float(np.percentile(rat, 2.5)), 3), round(float(np.percentile(rat, 97.5)), 3)])
    # typed minus flat predicted rate
    for meas, ia, ib in (('ask', names.index('typed_ask'), names.index('flat_ask')), ('cal_cap', names.index('typed_cal_cap'), names.index('flat_cal_cap'))):
        dif = bs[:, ia] - bs[:, ib]; d[f'typed_minus_flat_pred_{meas}'] = dict(point=round(float(pt[ia] - pt[ib]), 4), CI95=[round(float(np.percentile(dif, 2.5)), 4), round(float(np.percentile(dif, 97.5)), 4)])
    nights = sorted({kg[0] for kg in ks})
    A1[f'k{k}'] = dict(n_games=len(ks), nights=len(nights), date_min=nights[0], date_max=nights[-1], n_days=len(nights), n_games_by_night=dict(collections.Counter(kg[0] for kg in ks)), tag='TOO SHORT (3 nights); TOO THIN (games)', **d)
    # compare obs to Exp 182
    e182 = json.load(open(f'{SD}/exp182_partC_samegame_results.json'))[f'k{k}']
    A1[f'k{k}']['vs_exp182_obs'] = [round(d['obs']['mean'], 4), e182['obs']['mean']]
    print('A1', k, A1[f'k{k}']['obs'], A1[f'k{k}']['typed_ask'], A1[f'k{k}']['flat_ask'], flush=True)
out['A1'] = A1
out['runtime_s'] = round(time.time() - T0)
json.dump(out, open(f'{SD}/exp184_partA_typed_rescore_results.json', 'w'), indent=1, default=str)
print('DONE', out['runtime_s'], 's')
