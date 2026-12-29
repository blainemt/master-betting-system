"""Exp 182 Part C: V-176a same-game NBA prop sets k=5,10 on graded_complete tickets (V-232a). Spec exp182_SPEC_exploratory.md (hashed first). Read-only."""
import json, math, collections, ast
import numpy as np
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'
src = open(f'{SD}/exp180_partA_longticket.py').read(); ns = {'__name__': 'e180prefix'}
exec(compile(src[:src.index('def build(')], 'e180prefix', 'exec'), ns)
Pool, TM = ns['Pool'], ns['TM']; B = 4000; rng = np.random.default_rng(176)
LR = json.load(open(f'{SD}/exp180_leg_results.json'))['legs']
rows = [json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
corr = {r['corrects_ref_id']: r for r in rows if r.get('event') == 'missed_legs_final_regrade' and r.get('graded_complete') in (True, 'True')}
byid = {r['id']: r for r in rows if r.get('id') and r.get('event') != 'missed_legs_final_regrade'}
out = dict(spec_sha256=open(f'{SD}/exp182_SHA256_spec.txt').read().split()[0], seed=176, B=B, n_graded_complete_rows=len(corr))
# agreement check: per ticket, missed legs from exp180 finalized results vs missed_legs_final
agree = 0; tot = 0; dis = []
for x in TM:
    key = x['key']; cr = [c for rid, c in corr.items() if c.get('ticker') == key]
    if not cr: continue
    mine = sorted(t for t, sd in x['legs'] if t in LR and LR[t]['result'] != sd); theirs = cr[0]['missed_legs_final']
    theirs = ast.literal_eval(theirs) if isinstance(theirs, str) else theirs; th = sorted(m['ticker'] for m in theirs); tot += 1; agree += (mine == th)
    if mine != th: dis.append((x['tag'], len(mine), len(th)))
out['agreement_with_correction_rows'] = dict(tickets_compared=tot, identical_missed_sets=agree, disagreements=dis[:10])
gc_tickets = {c['ticker'] for c in corr.values()}; TMg = [x for x in TM if x['key'] in gc_tickets]; out['n_tickets_graded_complete_in_TM'] = len(TMg)
NBA = ('KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT')
pools = {n: Pool(n) for n in sorted({x['night'] for x in TMg})}
graded_legs = {l for x in TMg for l in x['legs']}
def sets_for(P, k, nsamp=2000, seed=0):
    r = np.random.default_rng(seed); byg = collections.defaultdict(list)
    for i, l in enumerate(P.L):
        if l in graded_legs and l[0].split('-')[0] in NBA and P.info[i]['kind'] == 'prop' and l[0] in LR and LR[l[0]]['result'] in ('yes', 'no'): byg[P.game[i]].append(i)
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
        hit = np.array([[int(LR[P.L[i][0]]['result'] == P.L[i][1]) for i in s] for s in subs]); allhit = hit.all(1).astype(float)
        d = dict(n_legs_pool=len(E), n_subsets=len(subs), obs=float(allhit.mean()), mean_leg_hit=float(hit.mean()))
        for m in ('ask', 'cal_cap'):
            d[f'ind_{m}'] = float(np.mean([math.exp(float(np.log(P.p[m][s]).sum())) for s in subs])); d[f'rho_{m}'] = float(np.mean([math.exp(P.logP(s, m)) for s in subs]))
        res[(P.night, g)] = d
    return res
def agg(res, label):
    ks = list(res); 
    if len(ks) < 3: return dict(label=label, n_games=len(ks), note='too few games')
    A = np.array([[res[k_][f] for f in ('obs', 'ind_ask', 'ind_cal_cap', 'rho_ask', 'rho_cal_cap', 'mean_leg_hit')] for k_ in ks]); pt = A.mean(0); bs = []
    for _ in range(B): bs.append(A[rng.integers(len(ks), size=len(ks))].mean(0))
    bs = np.array(bs); names = ('obs', 'ind_ask', 'ind_cal_cap', 'rho_ask', 'rho_cal_cap', 'mean_leg_hit'); r = {n: dict(mean=round(float(pt[i]), 4), CI95=[round(float(np.percentile(bs[:, i], 2.5)), 4), round(float(np.percentile(bs[:, i], 97.5)), 4)]) for i, n in enumerate(names)}
    for i, n in enumerate(names[1:5], 1):
        rat = bs[:, 0] / np.maximum(bs[:, i], 1e-9); r['ratio_obs_over_' + n] = dict(point=round(float(pt[0] / pt[i]), 3), CI95=[round(float(np.percentile(rat, 2.5)), 3), round(float(np.percentile(rat, 97.5)), 3)])
    nights = sorted({k_[0] for k_ in ks}); return dict(label=label, n_games=len(ks), nights=len(nights), date_min=nights[0], date_max=nights[-1], n_days=len(nights), n_games_by_night=dict(collections.Counter(k_[0] for k_ in ks)), mean_pool_legs=round(float(np.mean([res[k_]['n_legs_pool'] for k_ in ks])), 1), tag='TOO SHORT (3 nights); TOO THIN (games)', **r)
for k in (5, 10):
    res = {}
    for n, P in pools.items(): res.update(sets_for(P, k, seed=k))
    out[f'k{k}'] = agg(res, f'same-game NBA prop sets k={k}, graded_complete legs')
    out[f'k{k}_per_game'] = {f'{a}|{b}': {kk: (round(v, 4) if isinstance(v, float) else v) for kk, v in d.items()} for (a, b), d in res.items()}
json.dump(out, open(f'{SD}/exp182_partC_samegame_results.json', 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in out.items() if not k.endswith('per_game')}, indent=1, default=str))
