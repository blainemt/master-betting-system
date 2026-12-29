"""Exp 186 Part A2 (post-hoc, descriptive): see exp186_ADDENDUM1_posthoc_comparator.md (hashed first). Reads Part A results only."""
import json, collections, math
import numpy as np
SD = '/workspace/master-betting/research/strategy_lab'
r = json.load(open(f'{SD}/exp186_partA_shapes_results.json')); cells = [c for c in r['cells'] if c['status'] == 'OK' and c['kind'] == 'shape']
out = {'addendum_sha256': [l.split()[0] for l in open(f'{SD}/exp186_SHA256_spec.txt') if 'ADDENDUM1' in l][0]}
A = [c for c in cells if c['pool'] == 'ALL']
# (a) shape effect at fixed n
sp = []; byk = collections.defaultdict(list)
for c in A: byk[(c['night'], c['M'], c['n'])].append(c)
for k, cs in sorted(byk.items()):
    if len(cs) < 3: continue
    row = dict(night=k[0], M=k[1], n=k[2], n_shapes=len(cs))
    for m in ('cal_cap', 'ask'):
        v = np.array([c[f'EV_typed_{m}'] for c in cs]); row[f'{m}_max_over_min'] = round(float(v.max() / v.min()), 3); row[f'{m}_max_over_median'] = round(float(v.max() / np.median(v)), 3); row[f'{m}_median'] = round(float(np.median(v)), 4)
    sp.append(row)
out['shape_effect_at_fixed_n'] = sp
out['shape_effect_summary'] = dict(median_max_over_median_cc=round(float(np.median([x['cal_cap_max_over_median'] for x in sp])), 3), median_max_over_median_ask=round(float(np.median([x['ask_max_over_median'] for x in sp])), 3), max_max_over_median_cc=max(x['cal_cap_max_over_median'] for x in sp), max_max_over_median_ask=max(x['ask_max_over_median'] for x in sp), n_groups=len(sp))
# n effect: median EV by n within (night, M)
ne = {}
for (nt, M, n), cs in sorted(byk.items()): ne.setdefault(f'{nt}|{M}', {})[n] = dict(cc=round(float(np.median([c['EV_typed_cal_cap'] for c in cs])), 4), ask=round(float(np.median([c['EV_typed_ask'] for c in cs])), 4), mu0=cs[0]['mu0'])
out['median_typed_EV_by_n'] = ne
# (b)/(c) best feasible per rung, baseline = cap None G 4 at same n
rung = {}
for nt in ('2026-12-02', '2026-12-03'):
    for M in (50, 100, 250, 750, 1000):
        cs = [c for c in A if c['night'] == nt and c['M'] == M]
        if not cs: rung[f'{nt}|{M}'] = None; continue
        b = max(cs, key=lambda c: c['EV_typed_cal_cap']); ba = max(cs, key=lambda c: c['EV_typed_ask'])
        base = [c for c in cs if c['n'] == b['n'] and c['cap'] is None and c['G'] == 4]
        rung[f'{nt}|{M}'] = dict(best_cc=dict(n=b['n'], cap=b['cap'], G=b['G'], F=b['F'], games=b['games'], EV_typed_cc=b['EV_typed_cal_cap'], EV_typed_ask=b['EV_typed_ask'], EV_flat_cc=b['EV_flat_cal_cap'], EV_ind_cc=b['EV_ind_cal_cap']), best_ask=dict(n=ba['n'], cap=ba['cap'], G=ba['G'], EV_typed_ask=ba['EV_typed_ask'], EV_typed_cc=ba['EV_typed_cal_cap']),
                                 builder180_same_n=(dict(EV_typed_cc=base[0]['EV_typed_cal_cap'], EV_typed_ask=base[0]['EV_typed_ask'], ratio_best_cc=round(b['EV_typed_cal_cap'] / base[0]['EV_typed_cal_cap'], 3), ratio_best_ask=round(ba['EV_typed_ask'] / base[0]['EV_typed_ask'], 3)) if base else None), n_feasible_shapes=len(cs), n_values=sorted({c['n'] for c in cs}), pay=min(M, 780))
out['best_feasible_per_rung'] = rung
# lower vs higher rungs (V-241b)
tab = {}
for nt in ('2026-12-02', '2026-12-03'):
    lo = [rung[f'{nt}|{M}']['best_cc']['EV_typed_cc'] for M in (50, 100, 250) if rung[f'{nt}|{M}']]; hi = [rung[f'{nt}|{M}']['best_cc']['EV_typed_cc'] for M in (750, 1000) if rung[f'{nt}|{M}']]
    loa = [rung[f'{nt}|{M}']['best_ask']['EV_typed_ask'] for M in (50, 100, 250) if rung[f'{nt}|{M}']]; hia = [rung[f'{nt}|{M}']['best_ask']['EV_typed_ask'] for M in (750, 1000) if rung[f'{nt}|{M}']]
    tab[nt] = dict(cc_50_100_250=lo, cc_750_1000=hi, mean_ratio_low_over_high_cc=round(float(np.mean(lo) / np.mean(hi)), 3), ask_50_100_250=loa, ask_750_1000=hia, mean_ratio_low_over_high_ask=round(float(np.mean(loa) / np.mean(hia)), 3))
out['V241b_low_vs_high_rungs'] = tab
# (d) NHL EV>1 at ask deflated
nhl = [c for c in r['cells'] if c['pool'] == 'NHL' and c['status'] == 'OK' and c['EV_typed_ask'] > 1]; mult = (0.865 - 0.0150) / 0.865
out['NHL_EV_gt1_at_ask'] = dict(n_cells=len(nhl), per_leg_mult_used=round(mult, 5), cells=[dict(night=c['night'], M=c['M'], n=c['n'], cap=c['cap'], G=c['G'], EV_typed_ask=c['EV_typed_ask'], EV_typed_cc=c['EV_typed_cal_cap'], EV_ind_ask=c['EV_ind_ask'], EV_ask_after_scout173_gap_approx=round(c['EV_typed_ask'] * mult ** c['n'], 4)) for c in nhl],
                                note='NHL same-game pairs use the OLD rho .1196 (not typed); NHL NO legs mostly same side so positive. approx deflation assumes every leg is NHL NO at the pool median ask.')
# (e) sign convention
rt = [c['EV_typed_cal_cap'] / c['EV_typed_ag_cal_cap'] for c in A if c['EV_typed_ag_cal_cap'] > 0]; ra = [c['EV_typed_ask'] / c['EV_typed_ag_ask'] for c in A if c['EV_typed_ag_ask'] > 0]
out['sign_convention'] = dict(n_cells=len(rt), signed_over_agnostic_cc=dict(median=round(float(np.median(rt)), 4), p10=round(float(np.percentile(rt, 10)), 4), p90=round(float(np.percentile(rt, 90)), 4)), signed_over_agnostic_ask=dict(median=round(float(np.median(ra)), 4), p10=round(float(np.percentile(ra, 10)), 4), p90=round(float(np.percentile(ra, 90)), 4)))
# multiplicity data
tb = r['shape_table']; ALL = [t for t in tb if t['pool'] == 'ALL']; both = [t for t in ALL if len(t['nights_ok']) == 2 and all(nt in t for nt in ('2026-12-02', '2026-12-03'))]
one = [t for t in both if any(t[nt]['ratio']['cc'] >= 1.15 or t[nt]['ratio']['ask'] >= 1.15 for nt in ('2026-12-02', '2026-12-03'))]
out['multiplicity'] = dict(shape_cells_all=len(ALL), built_both_nights_with_default=len(both), n_with_ratio_ge_1_15_any_measure_any_night=len(one), by_M=dict(collections.Counter(t['M'] for t in both)), max_min_ratio=max([t['min_ratio_over_nights_measures'] for t in both], default=None), default_seed_spread_cc={k: [round(v['EV_typed_cal_cap_range'][0], 4), round(v['EV_typed_cal_cap_range'][1], 4), round(v['EV_typed_cal_cap'], 4)] for k, v in r['default_results'].items() if k.startswith('ALL')})
json.dump(out, open(f'{SD}/exp186_partA2_posthoc_results.json', 'w'), indent=1, default=str)
for k in ('shape_effect_summary', 'V241b_low_vs_high_rungs', 'sign_convention', 'multiplicity'): print(k, json.dumps(out[k], default=str)[:1500])
for k, v in out['best_feasible_per_rung'].items(): print(k, json.dumps(v, default=str)[:700])
print('NHL', json.dumps(out['NHL_EV_gt1_at_ask'], default=str)[:1800])
print('medianEV by n', json.dumps(out['median_typed_EV_by_n'], default=str)[:2500])
