"""Exp 188 Part A4: decision table (reads exp188_partA_edgebudget_results.json and exp188_partA3_edges_results.json). Spec rule: supported = edge CI lower > e*; point-only = point > e* but CI lower <= e*; else none."""
import json, numpy as np
SD = '/workspace/master-betting/research/strategy_lab'
A = json.load(open(f'{SD}/exp188_partA_edgebudget_results.json')); E = json.load(open(f'{SD}/exp188_partA3_edges_results.json'))
NG = [2, 3, 5, 10, 20, 45, 90]; AS = [0.60, 0.75, 0.85, 0.92, 0.97]
def typed(n, a, key):
    v = []
    for nt in ('2026-12-02', '2026-12-03'):
        c = A['A2_typed'][f'{nt}|{n}|{a}']
        if c.get('status') == 'OK' and c[key]: v.append(c[key]['median_pp'])
    return None if not v else round(float(np.mean(v)), 3)
tab = {}
for n in NG:
    for a in AS:
        i = A['A2_independent'][f'point|{n}|{a}']
        tab[f'{n}|{a}'] = dict(e_ind_pp=i['e_star_pp'], e_ind_lo_mu_pp=A['A2_independent'][f'lo|{n}|{a}']['e_star_pp'], e_ind_hi_mu_pp=A['A2_independent'][f'hi|{n}|{a}']['e_star_pp'], e_typed_ask_pp=typed(n, a, 'e_star_ask_based'), e_typed_calcap_pp=typed(n, a, 'e_star_cal_cap'), saturated_ind=i['saturated'])
# edges with CI on file (gross hit-ask unless flagged)
cells = []
for blk in ('U1_over_ask', 'U2_model_p_ge_80_over_ask'):
    for k, v in E[blk].items():
        if v.get('n', 0) >= 300 and v.get('gross_CI95'): cells.append((blk[:2] + ':' + k, v['n'], v['gross_pp'], v['gross_CI95'][0], v['gross_CI95'][1]))
mx = max(cells, key=lambda c: c[3]); mp = max(cells, key=lambda c: c[2])
cells_u2 = [c for c in cells if c[0].startswith('U2')]
out = dict(table=tab, n_cells_n_ge_300=len(cells), max_CI_lower_cell=mx, max_point_cell=mp, n_cells_CI_lower_gt_0=sum(c[3] > 0 for c in cells), n_cells_point_gt_0=sum(c[2] > 0 for c in cells),
           U2_cells=cells_u2, min_e_star_typed_ask=min(t['e_typed_ask_pp'] for t in tab.values() if t['e_typed_ask_pp'] is not None and t['e_typed_ask_pp'] > 0.3 and t['e_typed_ask_pp'] < 5))
json.dump(out, open(f'{SD}/exp188_partA4_table_results.json', 'w'), indent=1)
print('max CI-lower cell', mx); print('max point cell', mp); print('cells n>=300', len(cells), 'CI lower>0:', out['n_cells_CI_lower_gt_0'], 'point>0:', out['n_cells_point_gt_0'])
print('rows n | a: typed-ask / typed-calcap / ind')
for n in NG: print(n, [(a, tab[f'{n}|{a}']['e_typed_ask_pp'], tab[f'{n}|{a}']['e_typed_calcap_pp'], tab[f'{n}|{a}']['e_ind_pp']) for a in AS])
for k, v in E['U2_model_p_ge_80_over_ask'].items():
    if v.get('n', 0) >= 100: print('U2', k, v['n'], v['gross_pp'], v['gross_CI95'], 'hit-model_p', v.get('hit_minus_model_p_pp'), 'mean ask', v['mean_ask'], 'mean model p', v.get('mean_model_p'))
print('U2 window', E['U2_window'])
