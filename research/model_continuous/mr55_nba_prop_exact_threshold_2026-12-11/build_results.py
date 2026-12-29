"""MR-55: merge all result files into results.json and evaluate the preregistered rules R1-R5. Also prints markdown tables used in REPORT.md."""
import json, os
here = os.path.dirname(os.path.abspath(__file__))
L = lambda n: json.load(open(os.path.join(here, n)))
D12, D3, X1, X2, X3, X4, X5 = L('results_d1d2.json'), L('results_d3.json'), L('results_extra.json'), L('results_extra2.json'), L('results_extra3.json'), L('results_extra4.json'), L('results_extra5.json')
X6 = L('results_extra6.json')
STATS = ['threes', 'rebounds', 'assists', 'points']; LAB = {'points': 'PTS', 'rebounds': 'REB', 'assists': 'AST', 'threes': '3PT'}
# R1
r1 = dict(n_legs=D3['n_unique_legs'], matched=D3['n_matched_to_snapshot'], reproduced_by_P_ge_X=D3['n_reproduced_within_1e-6_by_P(Y>=X)'], max_abs_err=D3['max_err_P(Y>=X)_among_matched'], alt_mapping_matches=0, bug=False)
r1['alt_mapping_matches'] = sum(v for k, v in D3['mapping_best_match_counts'].items() if k != 'P(Y>=X)')
r1['bug'] = not (r1['reproduced_by_P_ge_X'] >= .95*r1['matched'])
# R2
r2 = {}
for st in STATS:
    g = D12['stats'][st]['gaps']; h, c, l = g['hold2526']['S2'], g['cv2425']['S2'], g['PB_live2627']['S2']
    a = h['exact']['ci'][0] > 0; b = c['exact']['gap'] > 0; d = l['exact']['gap'] >= 0
    t = h['tail']['ci'][0] > 0 and c['tail']['gap'] > 0 and l['tail']['gap'] >= 0
    r2[st] = dict(hold_exact_gap=h['exact']['gap'], hold_exact_ci=h['exact']['ci'], hold_ci_lower_gt0=a, cv_point_gt0=b, live_point_ge0=d, exact_real=bool(a and b and d), tail_also_real=bool(a and b and d and t))
# R3
fam = []
for st in STATS:
    for v, x in D12['stats'][st]['variants']['PB_hold2526'].items(): fam.append((x['S2']['p'], st, v))
fam.sort(); m = len(fam); holm = {}; run = 0
for i, (p, st, v) in enumerate(fam): run = max(run, min(1, p*(m-i))); holm[(st, v)] = run
r3 = {}
for st in STATS:
    S = D12['stats'][st]['variants']
    for v in S['PB_hold2526']:
        a = S['PB_hold2526'][v]; c = S['hold2526'][v]; l = S['PB_live2627'].get(v)
        ca = a['S2']['d'] > 0 and a['S2']['ci'][0] > 0 and holm[(st, v)] < .05
        cb = a['S1']['d'] >= 0; cc = c['S2']['d'] > 0; cd = (l['S2']['d'] > 0) if l else None; ce = a['S3']['d'] > -0.001
        r3[f'{st}_{v}'] = dict(S2_dLL=a['S2']['d'], S2_ci=a['S2']['ci'], holm_p=holm[(st, v)], a=ca, b=cb, c=cc, d=cd, e=ce, pass_R3=bool(ca and cb and cc and cd and ce) if cd is not None else False, live_S2_dLL=l['S2']['d'] if l else None, live_S2_ci=l['S2']['ci'] if l else None,
                               S2b_hold_dLL=X1[st]['PB_hold2526']['S2b_85_95'].get(v, {}).get('dLL_vs_V0', {}).get('d') if v in X1[st]['PB_hold2526']['S2b_85_95'] else None, S2b_live_dLL=X1[st]['PB_live2627']['S2b_85_95'].get(v, {}).get('dLL_vs_V0', {}).get('d') if v in X1[st]['PB_live2627']['S2b_85_95'] else None)
passers = [k for k, v in r3.items() if v['pass_R3']]
R = dict(round='MR-55', seed=20261211, B=2000, prereg_commit='081e6cdcb',
         verdict=dict(bug='NO (R1)', exact_threshold_deficiency='DROP: not real for any stat (R2)', distribution_variants='R3 passes (statistically) for: ' + ', '.join(passers) + ' - all tiny; recommend nothing for live; rebounds V3 the only consistently signed one', overall='KEEP (no change to served mapping or distribution); no BUG',
                      confidence=dict(no_off_by_one='high', no_exact_mass_deficiency_pooled='moderate-high', variants_economic_value='low', three_point_X34_haircut_hypothesis='low-moderate (post hoc)')),
         R1=r1, R2=r2, R3=r3, holm_family_size=m, d1d2=D12, dec10=D3, extra_exploratory=dict(gaps_and_tradable_band=X1, V6_vs_V2_and_dec10_leg_LL=X2, by_threshold_band_V0=X3, V3_flattening=X4, threes_X34=X5, low_yes_floors_no_role_filter=X6))
json.dump(R, open(os.path.join(here, 'results.json'), 'w'), indent=1, default=float)
print('R1', r1); print('passers', passers)
for st in STATS: print('R2', st, r2[st])
