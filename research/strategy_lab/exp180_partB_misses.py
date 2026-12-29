"""Exp 180 Part B (IDEA-232 full grading) + Part C V-59a. Spec exp180_SPEC_exploratory.md (hashed). Read-only on receipts; leg results from exp180_leg_results.json (public Kalshi GET)."""
import json, ast, math, collections, re
import numpy as np
SD = '/workspace/master-betting/research/strategy_lab'
src = open(f'{SD}/exp177_mc_cap_v122a_v227a.py').read(); ns = {'__name__': 'e177prefix'}
exec(compile(src[:src.index('# ---------------- assignments')], 'e177prefix', 'exec'), ns)
parse, ASK, CAP, TM, T, SET, VARS, make_pool, sim, cals = (ns[k] for k in ('parse', 'ASK', 'CAP', 'TM', 'T', 'SET', 'VARS', 'make_pool', 'sim', 'cals')); RHO = VARS['primary_R1.005'][0]
res = json.load(open(f'{SD}/exp180_leg_results.json'))['legs']; v2 = ns['v2']
def fam(t):
    s = t.split('-')[0]
    if s in ('KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT'): return 'NBA props'
    if s.startswith('KXNBA'): return 'NBA game lines'
    if s.startswith('KXNHL'): return 'NHL'
    if s == 'KXNCAAMBSPREAD': return 'CBB spread'
    if s == 'KXNCAAMBTOTAL': return 'CBB total'
    if s == 'KXNCAAMBGAME': return 'CBB ML'
    return 'other'
def miss(l):
    r = res[l[0]]['result'] if l[0] in res else None
    return None if r not in ('yes', 'no') else (l[1] != r)
out = dict(spec_sha256=open(f'{SD}/exp180_SHA256_spec.txt').read().split()[0], rho=RHO)
rng_b = np.random.default_rng(180)
# ---- ticket-level grading
tix = []
for x in TM:
    ms = [miss(l) for l in x['legs']]; unk = sum(m is None for m in ms); nm = sum(1 for m in ms if m); r = T[x['key']]
    tix.append(dict(key=x['key'], tag=x['tag'], night=x['night'], n=len(ms), misses=nm, unk=unk, won=x['won'], floor=r.get('floor_test'), legs=x['legs'], games=x['games']))
# validation
sub_ok = 0; sub_n = 0; under = []
for t in tix:
    s = SET.get(t['key'], {}); ml = s.get('missed_legs')
    if ml:
        ml = ast.literal_eval(ml) if isinstance(ml, str) else ml; theirs = {m['ticker'] for m in ml}; mine = {l[0] for l in t['legs'] if miss(l)}
        sub_n += 1; sub_ok += theirs <= mine; under.append((t['tag'], t['n'], len(theirs), t['misses'], s.get('graded_at')))
out['validation'] = dict(settled_with_missed_legs=sub_n, missed_legs_subset_of_full_grade=sub_ok, won_iff_zero_misses=all(((str(t['won']) == 'True') == (t['misses'] == 0 and t['unk'] == 0)) for t in tix if t['won'] is not None),
                          n_tickets=len(tix), n_unknown_legs=sum(t['unk'] for t in tix), tickets_with_unknown=sum(1 for t in tix if t['unk']))
d3 = [t for t in tix if t['night'] == '2026-12-03' and 20 <= t['n'] <= 39]
cl = [u[2] for u in under if u[0] in {t['tag'] for t in d3}]
# claim reproduction from missed_legs rows (Dec 3, 20-39 legs)
mlc = []
for t in d3:
    s = SET.get(t['key'], {}); ml = s.get('missed_legs'); ml = ast.literal_eval(ml) if isinstance(ml, str) else ml; mlc.append(len(ml) if ml is not None else None)
out['claim_reproduction_from_missed_legs'] = dict(n=len(d3), n_with_missed_legs=sum(m is not None for m in mlc), exactly_one=sum(m == 1 for m in mlc), mean=round(float(np.mean([m for m in mlc if m is not None])), 3), graded_at=sorted({str(SET[t['key']].get('graded_at')) for t in d3}))
def hist(S): c = collections.Counter(min(t['misses'], 10) for t in S); return {k: c[k] for k in sorted(c)}
def summ(S):
    if not S: return dict(n=0)
    m = np.array([t['misses'] for t in S]); days = sorted({t['night'] for t in S}); games = {g for t in S for g in t['games']}
    return dict(n_tickets=len(S), date_min=days[0], date_max=days[-1], n_days=len(days), n_games=len(games), mean_misses=round(float(m.mean()), 3), share_0=round(float((m == 0).mean()), 3), share_exactly1=round(float((m == 1).mean()), 3), share_ge2=round(float((m >= 2).mean()), 3), exactly1=int((m == 1).sum()), hist=hist(S), tickets_with_unknown_legs=sum(1 for t in S if t['unk']), label='TOO SHORT (n_days < 14)')
out['observed'] = dict(all_54=summ(tix), dec1=summ([t for t in tix if t['night'] == '2026-12-01']), dec2=summ([t for t in tix if t['night'] == '2026-12-02']), dec3=summ([t for t in tix if t['night'] == '2026-12-03']), dec3_20_39_legs=summ(d3))
# ---- model prediction: per night sims, misses per ticket under cal_cap / ask, primary correlated and independent
NSIM = 20000; pred = {}
def sim_night(night, probs, rho, nested, seed):
    S = [t for t in tix if t['night'] == night]; legs = sorted({l for t in S for l in t['legs'] if l[0] in probs}); pool = make_pool(legs); ix = {l: i for i, l in enumerate(pool[0])}
    hits = sim(pool, probs, rho, nested, NSIM, np.random.default_rng([seed, int(night[-2:])]))
    return {t['key']: (~hits[:, [ix[l] for l in t['legs'] if l in ix]]).sum(1) for t in S}
MS = {}
for mname, probs in (('cal_cap', CAP), ('ask', ASK)):
    for vname, rho, nested in (('primary', RHO, True), ('independent', 0.0, False)):
        d = {}
        for night in ('2026-12-01', '2026-12-02', '2026-12-03'): d.update(sim_night(night, probs, rho, nested, 180))
        MS[(mname, vname)] = d
def predict(S, label):
    r = {}
    for (mname, vname), d in MS.items():
        M = np.stack([d[t['key']] for t in S], 1); tot = M.sum(1); one = (M == 1).sum(1); zero = (M == 0).sum(1); obs_tot = sum(t['misses'] for t in S); obs_one = sum(t['misses'] == 1 for t in S)
        r[f'{mname}|{vname}'] = dict(expected_mean_misses=round(float(M.mean()), 3), pred_mean_misses_90=[round(float(np.percentile(tot, 5)) / len(S), 3), round(float(np.percentile(tot, 95)) / len(S), 3)], expected_share_exactly1=round(float((M == 1).mean()), 3),
                                    exactly1_count_pred_mean=round(float(one.mean()), 2), exactly1_count_pred_90=[int(np.percentile(one, 5)), int(np.percentile(one, 95))], P_total_misses_ge_obs=round(float((tot >= obs_tot).mean()), 4), P_exactly1_count_le_obs=round(float((one <= obs_one).mean()), 4), obs_total=obs_tot, obs_exactly1=obs_one)
    return r
out['prediction_vs_observed'] = dict(all_54=predict(tix, 'all'), dec3_20_39_legs=predict(d3, 'd3'))
# ---- splits by floor and family (ticket level)
def fl(t): return str(t['floor'])
flo = collections.defaultdict(list)
for t in tix: flo[fl(t)].append(t)
out['by_floor_test'] = {k: dict(summ(v), **{'expected_mean_misses_cal_cap_primary': round(float(np.mean(np.stack([MS[('cal_cap', 'primary')][t['key']] for t in v], 1))), 3), 'expected_share_exactly1_cal_cap_primary': round(float((np.stack([MS[('cal_cap', 'primary')][t['key']] for t in v], 1) == 1).mean()), 3)}) for k, v in sorted(flo.items())}
# one-miss tickets: family of the missed leg; all misses by family
fm = collections.Counter(); fl_cnt = collections.Counter(); one_fam = collections.Counter()
for t in tix:
    for l in t['legs']:
        fl_cnt[fam(l[0])] += 1
        if miss(l): fm[fam(l[0])] += 1; one_fam[fam(l[0])] += (t['misses'] == 1)
out['miss_by_family_ticket_leg_slots'] = {k: dict(slots=fl_cnt[k], misses=fm[k], miss_rate=round(fm[k] / fl_cnt[k], 3), misses_on_exactly_one_miss_tickets=one_fam[k]) for k in fl_cnt}
# ---- leg-level calibration, distinct legs (ticker, side), game-clustered bootstrap
legs = {}
for t in tix:
    for l in t['legs']:
        if l in legs or l[0] not in ASK or l[0] not in CAP or miss(l) is None: continue
        legs[l] = dict(fam=fam(l[0]), game=parse(l[0])['game'], ask=ASK[l[0]], cap=CAP[l[0]], cu=float(np.mean(cals[l[0]])), hit=0 if miss(l) else 1, fee=None)
# stored fee
feeof = {}
for k, r in T.items():
    for l in r['legs']:
        if l.get('fee') is not None: feeof.setdefault(l['ticker'], float(l['fee']))
for l, d in legs.items(): d['fee'] = feeof.get(l[0], 0.07 * d['ask'] * (1 - d['ask']))
def boot(S, fn, B=4000):
    games = sorted({d['game'] for d in S}); idx = {g: [i for i, d in enumerate(S) if d['game'] == g] for g in games}; v = []
    for _ in range(B):
        pick = rng_b.integers(len(games), size=len(games)); ii = [i for g in pick for i in idx[games[g]]]; v.append(fn([S[i] for i in ii]))
    return [round(float(np.percentile(v, 5)), 4), round(float(np.percentile(v, 95)), 4)]
def legstats(S):
    if not S: return dict(n_legs=0)
    f = lambda X, k: float(np.mean([d['hit'] - d[k] for d in X]))
    return dict(n_legs=len(S), n_games=len({d['game'] for d in S}), hit=round(float(np.mean([d['hit'] for d in S])), 4), mean_ask=round(float(np.mean([d['ask'] for d in S])), 4), mean_cal_cap=round(float(np.mean([d['cap'] for d in S])), 4), mean_cal_use=round(float(np.mean([d['cu'] for d in S])), 4),
                hit_minus_ask=round(f(S, 'ask'), 4), CI90_hit_minus_ask=boot(S, lambda X: f(X, 'ask')), hit_minus_cal_cap=round(f(S, 'cap'), 4), CI90_hit_minus_cal_cap=boot(S, lambda X: f(X, 'cap')), hit_minus_cal_use=round(f(S, 'cu'), 4), CI90_hit_minus_cal_use=boot(S, lambda X: f(X, 'cu')))
LS = list(legs.values()); gdates = sorted({re.search(r'-(\d\d[A-Z]{3}\d\d)', k[0]).group(1) for k in legs}); 
out['leg_level_by_family'] = dict(_all=dict(legstats(LS), date_min='2026-12-01', date_max='2026-12-03', n_days=3, label='TOO SHORT'), **{fm_: legstats([d for d in LS if d['fam'] == fm_]) for fm_ in sorted({d['fam'] for d in LS})})
# ---- V-59a fee drag
def band(lo, hi): return [d for d in LS if lo <= d['ask'] < hi]
def fd(S): return float(np.mean([d['hit'] - d['ask'] - d['fee'] for d in S]))
v59 = {}
for nm, (lo, hi) in {'0.75-0.85 (V-59a)': (.75, .85), '0.85-0.95 (context)': (.85, .95), '0.90-1.00 (context)': (.90, 1.01)}.items():
    S = band(lo, hi)
    v59[nm] = dict(n_legs=len(S), n_games=len({d['game'] for d in S}), hit=round(float(np.mean([d['hit'] for d in S])), 4) if S else None, mean_ask=round(float(np.mean([d['ask'] for d in S])), 4) if S else None, mean_fee=round(float(np.mean([d['fee'] for d in S])), 4) if S else None,
                   hit_minus_ask=round(float(np.mean([d['hit'] - d['ask'] for d in S])), 4) if S else None, hit_minus_ask_plus_fee=round(fd(S), 4) if S else None, CI90=boot(S, fd) if S else None, date_min='2026-12-01', date_max='2026-12-03', n_days=3, label='TOO SHORT; one-night-dominated, exploratory')
out['V59a_fee_drag'] = v59
json.dump(out, open(f'{SD}/exp180_partB_misses_results.json', 'w'), indent=1)
print(json.dumps({k: out[k] for k in ('validation', 'claim_reproduction_from_missed_legs')}, indent=1))
for k in ('all_54', 'dec3_20_39_legs'): print(k, json.dumps(out['observed'][k])); print(json.dumps(out['prediction_vs_observed'][k], indent=0))
