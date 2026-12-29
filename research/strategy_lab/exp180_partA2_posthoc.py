"""Exp 180 Part A addendum 2 (POST-HOC, descriptive; see exp180_ADDENDUM2_posthoc.md): F range by n, 90-vs-30 flag with the independent-product EV and a nominal slope for incomplete cells, V-231b with a wider ~.80 band."""
import json, math, collections
import numpy as np
SD = '/workspace/master-betting/research/strategy_lab'
src = open(f'{SD}/exp180_partA_longticket.py').read(); ns = {'__name__': 'e180defs'}
exec(compile(src[:src.index('# ---------------- cells')], 'e180defs', 'exec'), ns)
Pool, build, evaluate, mu_at, co, samp, NS, SAT = (ns[k] for k in ('Pool', 'build', 'evaluate', 'mu_at', 'co', 'samp', 'NS', 'SAT')); np_ = np
R = json.load(open(f'{SD}/exp180_partA_longticket_results.json')); C = R['cells']; out = {}
FL = {'.75': .75, '.80': .80, '.85': .85, '.90': .90}
fr = {}
for night in ('2026-12-02', '2026-12-03'):
    P = Pool(night)
    for fn, f in FL.items():
        E = [i for i in range(P.n) if P.cu[i] >= f]; ws = np.sort(P.w[E])
        fr[f'{night}|{fn}'] = {str(n): (None if len(E) < n else dict(F_min=round(float(math.exp(ws[:n].sum())), 1), F_max=round(float(math.exp(ws[-n:].sum())), 1), target_250=round(250 * mu_at(n, 'point'), 0), target_1000=round(1000 * mu_at(n, 'point'), 0))) for n in NS}
out['F_range_by_n_ignoring_compat'] = fr
# flag with independent EV and nominal slope -1 when lo/hi cells are missing
flags = {}
l90 = samp[:, 0] + samp[:, 1] * math.log(90); l30 = samp[:, 0] + samp[:, 1] * math.log(30); p90 = co[0] + co[1] * math.log(90); p30 = co[0] + co[1] * math.log(30)
for night in ('2026-12-02', '2026-12-03'):
    for M in (250, 750, 1000):
        a = C.get(f'main|{night}|.80 (PRIMARY)|{M}|90|point'); b = C.get(f'main|{night}|.80 (PRIMARY)|{M}|30|point')
        if not (a and b and a['status'] == 'OK' and b['status'] == 'OK'): flags[f'{night}|{M}'] = dict(status='NOT COMPARABLE', s90=a['status'] if a else None, s30=b['status'] if b else None); continue
        r = {}
        for meas, key in (('cal_cap_correlated', 'EV_per_$1_cal_cap'), ('cal_cap_independent', 'EV_per_$1_independent_cal_cap'), ('ask_correlated', 'EV_per_$1_ask')):
            pt = math.log(a[key]) - math.log(b[key]); d = pt - (l90 - p90) + (l30 - p30); lo, hi = float(np.percentile(d, 10)), float(np.percentile(d, 90))
            r[meas] = dict(EV_90=a[key], EV_30=b[key], ratio=round(math.exp(pt), 3), band80_ratio=[round(math.exp(lo), 3), round(math.exp(hi), 3)], flag='WORSE beyond markup CI' if hi < 0 else ('worse at point, within CI' if pt < 0 else 'not worse'))
        flags[f'{night}|{M}'] = r | dict(note='nominal slope -1 on the markup term (lo/hi cells not required); EXTRAPOLATED n=90')
out['flag_90_vs_30_nominal_slope'] = flags
# V-231b wide band
vb = {}
for night in ('2026-12-02', '2026-12-03'):
    P = Pool(night)
    for bn, (lo, hi) in {'B_wide ask .74-.86 (~.80)': (.74, .86)}.items():
        E = [i for i in range(P.n) if P.cu[i] >= .80 and lo <= P.ask[i] <= hi]
        if not E: vb[f'{night}|{bn}'] = dict(status='EMPTY'); continue
        wbar = float(np.mean(P.w[E])); n = 30
        for _ in range(10):
            nn = int(round(math.log(1000 * mu_at(max(2, n), 'point')) / wbar))
            if nn == n: break
            n = nn
        pack = P.pack(E, 100, seed=5); T = math.log(1000 * mu_at(n, 'point')); tick, st = build(P, E, n, T, [180, 11, int(night[-2:])]) if pack >= n else (None, 'POOL_LT_N')
        d = dict(band_eligible_legs=len(E), max_compatible_legs=pack, n_needed=n, status=st, mean_w=round(wbar, 4))
        if tick: d |= evaluate(P, tick, 1000)
        vb[f'{night}|{bn}'] = d
out['V231b_wide_band'] = vb
json.dump(out, open(f'{SD}/exp180_partA2_posthoc_results.json', 'w'), indent=1, default=str)
for k, v in fr.items():
    if '.80' in k: print(k, {n: (x and (x['F_min'], x['F_max'])) for n, x in v.items()}, 'tgt250', {n: (x and x['target_250']) for n, x in v.items()})
for k, v in flags.items(): print(k, json.dumps(v)[:900])
for k, v in vb.items(): print(k, {x: v.get(x) for x in ('band_eligible_legs', 'max_compatible_legs', 'n_needed', 'status', 'F', 'games', 'max_legs_one_game', 'mean_ask', 'EM_cal_cap', 'EM_ask', 'P_cal_cap', 'P_ask', 'EV_per_$1_cal_cap', 'EV_per_$1_ask', 'EV_per_$1_cal_use', 'EV_per_$1_independent_cal_cap')})
