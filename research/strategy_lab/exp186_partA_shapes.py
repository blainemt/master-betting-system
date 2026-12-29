"""Exp 186 Part A: IDEA-241 shape grid (typed-signed primary), V-241a family pools, V-241b rung table, ladder MC. Spec exp186_SPEC_exploratory.md (hashed first). Read-only."""
import os, sys, json, math, time, collections, statistics, multiprocessing as mp
import numpy as np
sys.path.insert(0, '/workspace/master-betting/research/strategy_lab')
import exp186_lib as L
TR = L.TR; SD = L.SD; T0 = time.time()
MS = [50, 100, 250, 750, 1000]; NSH = [8, 12, 16, 20, 30, 45]; SH = [0.15, 0.30, 0.50, None]; GS = [4, 8, 12]; NIGHTS = ['2026-12-02', '2026-12-03']
out = dict(spec_sha256=open(f'{SD}/exp186_SHA256_spec.txt').read().split()[0], grid=dict(n=NSH, share_cap=SH, G=GS, M=MS), sat=L.SAT, tol=L.TOL, iters=L.ITERS, restarts=L.NREST)
# Dec 4 receipts check
d4 = 0
for ln in open('/workspace/master-betting/data/real_kalshi_combos.jsonl'):
    r = json.loads(ln)
    if str(r.get('ts_pt') or r.get('placed_at') or '')[:10] == '2026-12-04': d4 += 1
out['dec4_receipts'] = d4
if d4: NIGHTS_NOTE = 'Dec 4 receipts exist but Pool() is built from TM (Dec 1-3 only); Dec 4 NOT included'; out['dec4_note'] = NIGHTS_NOTE
# ---- defaults from actual tickets
act = [x for x in L.TM if x['night'] in NIGHTS and len(x['legs']) >= 5 and x['m'] and x['m'] > 0]
def shape_of(x):
    g = collections.Counter(L.parse(t)['game'] for t, _ in x['legs']); n = len(x['legs']); return n, len(g), max(g.values()) / n
DEF = {}; out['default_derivation'] = {}
for M in MS:
    Mref = 750 if M == 1000 else M; S = [x for x in act if .6 * Mref <= x['m'] <= 1.4 * Mref]
    if not S: S = sorted(act, key=lambda x: abs(math.log(x['m'] / Mref)))[:3]
    sh = [shape_of(x) for x in S]; n = int(round(statistics.median([a[0] for a in sh]))); g = int(math.floor(statistics.median([a[1] for a in sh]))); s = statistics.median([a[2] for a in sh])
    cap = max(1, int(math.ceil(s * n - 1e-9))); DEF[M] = dict(n=n, G=min(g, n), cap=cap, share=round(cap / n, 3))
    out['default_derivation'][M] = dict(n_actual=len(S), tags=[x['tag'] for x in S], fills=[round(x['m'], 1) for x in S], n_legs=[a[0] for a in sh], games=[a[1] for a in sh], shares=[round(a[2], 3) for a in sh], default=DEF[M])
print('defaults', {M: DEF[M] for M in MS}, flush=True)
# ---- pools
POOLS = {}
for night in NIGHTS:
    P = L.Pool(night); POOLS[night] = P
FAMS = {'ALL': None, 'NHL': 'NHL', 'NCAAB': 'NCAAB spreads'}
def elig(night, pool):
    P = POOLS[night]; return [i for i in range(P.n) if P.cu[i] >= .80 and (FAMS[pool] is None or P.fam[i] == FAMS[pool])]
ELIG = {(n, p): elig(n, p) for n in NIGHTS for p in FAMS}
out['pool_info'] = {f'{p}|{n}': dict(eligible=len(ELIG[(n, p)]), games=len({POOLS[n].game[i] for i in ELIG[(n, p)]}), date_min=n, date_max=n, n_days=1, n_games=len({POOLS[n].game[i] for i in ELIG[(n, p)]})) for n in NIGHTS for p in FAMS}
# ---- identity gate (Exp 180 primary cell) + Exp 185 sign check
stored = json.load(open(f'{SD}/exp180_partA_longticket_results.json'))['cells']['main|2026-12-02|.80 (PRIMARY)|750|45|point']
P2 = POOLS['2026-12-02']; E2 = ELIG[('2026-12-02', 'ALL')]; Tg = math.log(750 * L.mu_at(45, 'point'))
tick, st = L.build(P2, E2, 45, Tg, [180, 1, 2, 80, 750, 45, 1]); ev = L.evaluate(P2, tick, 750)
ok = bool(tick) and ev['F'] == stored['F'] and ev['games'] == stored['games'] and ev['max_legs_one_game'] == stored['max_legs_one_game'] and abs(ev['P_cal_cap'] - stored['P_cal_cap']) / stored['P_cal_cap'] <= .02
idc = L.eval_ticket(P2, tick, 750)
out['identity_exp180_primary'] = dict(passed=ok, rebuilt=dict(F=ev['F'], games=ev['games'], max_legs_one_game=ev['max_legs_one_game'], P_cal_cap=ev['P_cal_cap']), stored=dict(F=stored['F'], games=stored['games'], max=stored['max_legs_one_game'], P_cal_cap=stored['P_cal_cap']),
                                      typed_signed_EV_cal_cap=idc['EV_typed_cal_cap'], typed_agnostic_EV_cal_cap=idc['EV_typed_ag_cal_cap'], flat_EV_cal_cap=idc['EV_flat_cal_cap'], ind_EV_cal_cap=idc['EV_ind_cal_cap'],
                                      typed_signed_EV_ask=idc['EV_typed_ask'], typed_agnostic_EV_ask=idc['EV_typed_ag_ask'], n_no_legs=idc['n_no'], note='Exp 185 reported typed (side-agnostic) cal_cap 0.5839 / ask 0.6054 for this cell')
print('identity', out['identity_exp180_primary'], flush=True)
# ---- tasks
def seed_of(night, M, n, cap, G, rep): return [186, int(night[-2:]), M, n, cap or 0, G or 0, rep]
def run(task):
    pool, night, M, n, cap, G, rep, kind = task
    P = POOLS[night]; E = ELIG[(night, pool)]; T = math.log(M * L.mu_at(n, 'point'))
    tick, st = L.build_shape(P, E, n, T, seed_of(night, M, n if kind == 'shape' else 9000 + n, cap, G, rep), cap, G)
    r = dict(pool=pool, night=night, M=M, n=n, cap=cap, G=G, rep=rep, kind=kind, status=st, mu0=round(L.mu_at(n, 'point'), 3), extrapolated_n_gt_45=n > 45)
    if tick:
        r.update(L.eval_ticket(P, tick, M)); r['legs'] = [list(P.L[i]) for i in tick]
    return r
tasks = []
for pool in FAMS:
    for night in NIGHTS:
        for M in MS:
            D = DEF[M]
            for rep in range(5): tasks.append((pool, night, M, D['n'], D['cap'], D['G'], rep, 'default'))
            for n in NSH:
                for s in SH:
                    cap = None if s is None else max(1, int(math.floor(s * n)))
                    for G in GS:
                        if G > n: continue
                        if cap is not None and cap * G < n: continue
                        tasks.append((pool, night, M, n, cap, G, 0, 'shape'))
print('tasks', len(tasks), flush=True)
with mp.get_context('fork').Pool(4) as pl: res = pl.map(run, tasks, chunksize=4)
print('grid done', round(time.time() - T0), 's', flush=True)
out['cells'] = [{k: v for k, v in r.items() if k != 'legs'} for r in res]
# ---- analysis
def key(r): return (r['pool'], r['night'], r['M'])
dfl = collections.defaultdict(list)
for r in res:
    if r['kind'] == 'default' and r['status'] == 'OK': dfl[key(r)].append(r)
def med(rs, f): return float(np.median([x[f] for x in rs]))
DEFV = {}
for k, rs in dfl.items():
    DEFV[k] = {f: med(rs, f) for f in ('EV_typed_cal_cap', 'EV_typed_ask', 'EV_typed_ag_cal_cap', 'EV_typed_ag_ask', 'EV_flat_cal_cap', 'EV_flat_ask', 'EV_ind_cal_cap', 'EV_ind_ask')}
    DEFV[k]['n_ok'] = len(rs); DEFV[k]['EV_typed_cal_cap_range'] = [min(x['EV_typed_cal_cap'] for x in rs), max(x['EV_typed_cal_cap'] for x in rs)]; DEFV[k]['EV_typed_ask_range'] = [min(x['EV_typed_ask'] for x in rs), max(x['EV_typed_ask'] for x in rs)]
    DEFV[k]['F_med'] = med(rs, 'F'); DEFV[k]['games_med'] = med(rs, 'games'); DEFV[k]['max_legs_med'] = med(rs, 'max_legs_one_game')
out['default_results'] = {f'{k[0]}|{k[1]}|{k[2]}': v for k, v in DEFV.items()}
out['default_infeasible'] = [f'{k[0]}|{k[1]}|{k[2]}' for k in {key(r) for r in res if r['kind'] == 'default'} if k not in DEFV]
shape_res = collections.defaultdict(dict)   # (pool, M, n, cap, G) -> night -> rec
for r in res:
    if r['kind'] == 'shape': shape_res[(r['pool'], r['M'], r['n'], r['cap'], r['G'])][r['night']] = r
def ratios(r, d):
    return {'cc': r['EV_typed_cal_cap'] / d['EV_typed_cal_cap'] if d['EV_typed_cal_cap'] > 0 else None, 'ask': r['EV_typed_ask'] / d['EV_typed_ask'] if d['EV_typed_ask'] > 0 else None,
            'cc_flat': r['EV_flat_cal_cap'] / d['EV_flat_cal_cap'] if d['EV_flat_cal_cap'] > 0 else None, 'ask_flat': r['EV_flat_ask'] / d['EV_flat_ask'] if d['EV_flat_ask'] > 0 else None,
            'cc_ind': r['EV_ind_cal_cap'] / d['EV_ind_cal_cap'] if d['EV_ind_cal_cap'] > 0 else None, 'ask_ind': r['EV_ind_ask'] / d['EV_ind_ask'] if d['EV_ind_ask'] > 0 else None}
passes = []; table = []
for (pool, M, n, cap, G), byn in shape_res.items():
    row = dict(pool=pool, M=M, n=n, cap=cap, G=G, nights_ok=[nt for nt in NIGHTS if byn.get(nt, {}).get('status') == 'OK'], nights_status={nt: byn.get(nt, {}).get('status') for nt in NIGHTS})
    for nt in NIGHTS:
        r = byn.get(nt)
        if r and r['status'] == 'OK' and (pool, nt, M) in DEFV:
            row[nt] = dict(ratio=ratios(r, DEFV[(pool, nt, M)]), EV_typed_cc=r['EV_typed_cal_cap'], EV_typed_ask=r['EV_typed_ask'], EV_flat_cc=r['EV_flat_cal_cap'], EV_flat_ask=r['EV_flat_ask'], EV_ind_cc=r['EV_ind_cal_cap'], EV_ind_ask=r['EV_ind_ask'], F=r['F'], games=r['games'], max_legs=r['max_legs_one_game'])
    ok2 = all(nt in row for nt in NIGHTS)
    row['pass_15pct_both_measures_both_nights'] = bool(ok2 and all(row[nt]['ratio']['cc'] and row[nt]['ratio']['ask'] and row[nt]['ratio']['cc'] >= 1.15 and row[nt]['ratio']['ask'] >= 1.15 for nt in NIGHTS))
    row['min_ratio_over_nights_measures'] = min([row[nt]['ratio'][m] for nt in NIGHTS for m in ('cc', 'ask') if nt in row and row[nt]['ratio'][m] is not None], default=None) if ok2 else None
    table.append(row)
    if row['pass_15pct_both_measures_both_nights']: passes.append(row)
out['shape_table'] = table
for pool in FAMS:
    sub = [r for r in table if r['pool'] == pool]
    out[f'pass_summary_{pool}'] = dict(n_shape_cells=len(sub), n_built_both_nights=sum(1 for r in sub if len(r['nights_ok']) == 2), n_pass=sum(1 for r in sub if r['pass_15pct_both_measures_both_nights']),
        passes=[dict(M=r['M'], n=r['n'], cap=r['cap'], G=r['G'], min_ratio=r['min_ratio_over_nights_measures']) for r in sub if r['pass_15pct_both_measures_both_nights']][:60])
# best shape per (pool, M) by min ratio
best = {}
for pool in FAMS:
    for M in MS:
        c = [r for r in table if r['pool'] == pool and r['M'] == M and r['min_ratio_over_nights_measures'] is not None]
        if c: b = max(c, key=lambda r: r['min_ratio_over_nights_measures']); best[f'{pool}|{M}'] = dict(n=b['n'], cap=b['cap'], G=b['G'], min_ratio=round(b['min_ratio_over_nights_measures'], 3), by_night={nt: dict(ratio=b[nt]['ratio'], EV_typed_cc=b[nt]['EV_typed_cc'], EV_typed_ask=b[nt]['EV_typed_ask'], EV_flat_cc=b[nt]['EV_flat_cc'], EV_flat_ask=b[nt]['EV_flat_ask'], F=b[nt]['F'], games=b[nt]['games'], max_legs=b[nt]['max_legs']) for nt in NIGHTS})
        else: best[f'{pool}|{M}'] = None
out['best_shape_per_M'] = best
# EV>1 plain statement
mx = collections.defaultdict(lambda: dict(v=-1, cell=None))
for r in res:
    if r['status'] != 'OK': continue
    for mode in ('typed', 'typed_ag', 'flat', 'ind'):
        for m in ('cal_cap', 'ask'):
            v = r[f'EV_{mode}_{m}']; k = f"{r['pool']}|{mode}|{m}"
            if v > mx[k]['v']: mx[k] = dict(v=v, cell=dict(night=r['night'], M=r['M'], n=r['n'], cap=r['cap'], G=r['G'], kind=r['kind'], F=r['F'], games=r['games'], max_legs=r['max_legs_one_game']))
out['max_EV_per_dollar'] = dict(mx); out['n_cells_EV_gt_1'] = {f'{p}|{mode}|{m}': sum(1 for r in res if r['status'] == 'OK' and r['pool'] == p and r[f'EV_{mode}_{m}'] > 1) for p in FAMS for mode in ('typed', 'typed_ag', 'flat', 'ind') for m in ('cal_cap', 'ask')}
# V-241b rung table (ALL pool): default and best, typed signed, per night
v241b = {}
for M in MS:
    v241b[M] = dict(default={nt: {m: DEFV[('ALL', nt, M)][f'EV_typed_{m}'] for m in ('cal_cap', 'ask')} for nt in NIGHTS if ('ALL', nt, M) in DEFV}, best=best.get(f'ALL|{M}'))
out['V241b_rung_table'] = v241b
# actual placed tickets typed EV (reference)
act_ref = []
for x in L.TM:
    if x['night'] not in NIGHTS or len(x['legs']) < 5 or not x['m']: continue
    P = POOLS[x['night']]; idx = {t: i for i, t in enumerate(P.L)}
    tick = [idx[l] for l in x['legs'] if l in idx]
    if len(tick) != len(x['legs']): continue
    act_ref.append(dict(night=x['night'], tag=x['tag'], n=len(tick), fill=round(x['m'], 1), EV_typed_cc=round(x['m'] * L.ticket_P(P, tick, 'cal_cap', 'typed'), 4), EV_typed_ask=round(x['m'] * L.ticket_P(P, tick, 'ask', 'typed'), 4), EV_flat_cc=round(x['m'] * L.ticket_P(P, tick, 'cal_cap', 'flat'), 4), EV_ind_cc=round(x['m'] * L.ticket_P(P, tick, 'cal_cap', 'ind'), 4)))
out['actual_tickets_reference'] = act_ref
out['actual_tickets_summary'] = {nt: dict(n=sum(1 for a in act_ref if a['night'] == nt), mean_EV_typed_cc=round(float(np.mean([a['EV_typed_cc'] for a in act_ref if a['night'] == nt])), 4), mean_EV_typed_ask=round(float(np.mean([a['EV_typed_ask'] for a in act_ref if a['night'] == nt])), 4), mean_EV_ind_cc=round(float(np.mean([a['EV_ind_cc'] for a in act_ref if a['night'] == nt])), 4)) for nt in NIGHTS}
json.dump(out, open(f'{SD}/exp186_partA_shapes_results.json', 'w'), indent=1, default=str); print('wrote results (pre-ladder)', round(time.time() - T0), 's', flush=True)
# ---- ladder MC (ALL pool): default vs best-per-rung
def ladder_tickets(night, variant):
    P = POOLS[night]; E = ELIG[(night, 'ALL')]; tk = []
    for M in MS:
        if variant == 'default': D = DEF[M]; n, cap, G = D['n'], D['cap'], D['G']
        else:
            b = best.get(f'ALL|{M}')
            if not b: D = DEF[M]; n, cap, G = D['n'], D['cap'], D['G']
            else: n, cap, G = b['n'], b['cap'], b['G']
        for rep in range(3):
            T = math.log(M * L.mu_at(n, 'point')); t, st = L.build_shape(P, E, n, T, [186, int(night[-2:]), M, 7000 + n, cap or 0, G or 0, 100 + rep + (50 if variant == 'best' else 0)], cap, G)
            if t: tk.append((M, rep, t))
    return tk
def ladder_mc(night, tk, nsim=200000, seed=1861):
    P = POOLS[night]; legs = sorted({i for _, _, t in tk for i in t}); pos = {i: j for j, i in enumerate(legs)}; hits = np.zeros((nsim, len(legs)), bool); rng = np.random.default_rng([seed, int(night[-2:])])
    by = collections.defaultdict(list)
    for i in legs: by[P.game[i]].append(i)
    for g, ix in by.items():
        lg = [TR.parse_leg(P.L[i][0], P.L[i][1]) for i in ix]; Rm, _ = L.corr_signed(lg, [P.L[i][1] for i in ix], signed=True); z = L.norm.ppf(np.clip([P.p['cal_cap'][i] for i in ix], 1e-9, 1 - 1e-9))
        try: Lc = np.linalg.cholesky(Rm + 1e-10 * np.eye(len(ix)))
        except np.linalg.LinAlgError: Lc = np.linalg.cholesky(L.nearest_psd(Rm) + 1e-8 * np.eye(len(ix)))
        x = rng.standard_normal((nsim, len(ix))) @ Lc.T; hits[:, [pos[i] for i in ix]] = x <= z[None, :]
    th = np.stack([hits[:, [pos[i] for i in t]].all(1) for _, _, t in tk], 1); pay = np.array([min(M, L.SAT) for M, _, _ in tk])
    cnt = collections.Counter(i for _, _, t in tk for i in set(t))
    r = dict(n_tickets=len(tk), P_ge1=float(th.any(1).mean()), exp_payout=float((th * pay).sum(1).mean()), stake=len(tk), EV_per_dollar=float((th * pay).sum(1).mean() / len(tk)), mean_ticket_P=float(th.mean()),
             max_shared_leg_fraction=round(max(cnt.values()) / len(tk), 3), n_legs_over_half=sum(1 for v in cnt.values() if v / len(tk) > .5), N_eff=round(L.neff([[P.game[i] for i in t] for _, _, t in tk]), 2),
             legs_per_ticket_mean=round(float(np.mean([len(t) for _, _, t in tk])), 1), games_per_ticket_mean=round(float(np.mean([len({P.game[i] for i in t}) for _, _, t in tk])), 1), n_by_rung={str(M): sum(1 for m_, _, _ in tk if m_ == M) for M in MS})
    return r
lad = {}
for night in NIGHTS:
    for variant in ('default', 'best'):
        tk = ladder_tickets(night, variant); lad[f'{night}|{variant}'] = ladder_mc(night, tk)
        print('ladder', night, variant, lad[f'{night}|{variant}'], flush=True)
out['ladder_mc'] = lad
out['verdict_header'] = dict(date_min=NIGHTS[0], date_max=NIGHTS[-1], n_days=2, n_games={f'{n}': len({POOLS[n].game[i] for i in ELIG[(n, 'ALL')]}) for n in NIGHTS}, label='TOO SHORT (2 nights); typed rhos fit on ~80% floors; markup mu0(n) is the Exp 180 fit (n only)')
json.dump(out, open(f'{SD}/exp186_partA_shapes_results.json', 'w'), indent=1, default=str); print('done', round(time.time() - T0), 's', flush=True)
