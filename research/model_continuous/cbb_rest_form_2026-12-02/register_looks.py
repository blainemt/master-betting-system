import json, sys
sys.path.insert(0, '..')
import look_ledger as L
r = json.load(open('results.json')); RND = 'cbb_rest_form_2026-12-02'
S1, S2, S3 = ('cbb_restform_20251205_20261128_homewin_test', 'cbb_restform_kalshi_pretip_winner_dec2025_nov2026', 'cbb_restform_bookclose_diag_dec2025_nov2026')
for s in (S1, S2, S3): assert L.look_count(s) == 0, s
n = r['n_test']
rows = []
d = r['deltas']
for g, ms in (('all', ['brier', 'logloss', 'margin_rmse']), ('rest', ['brier', 'logloss']), ('form', ['brier', 'logloss']), ('travel', ['brier', 'logloss'])):
    for m in ms:
        e = d[f'M_{g}'][m]; rows.append(L.register_look(S1, RND, f'M_{g}_{m}', e['effect'], e['ci'], n))
k = r['kalshi']['metrics']
for key in ('M_all_minus_ask_brier', 'M_all_minus_ask_logloss', 'M0_minus_ask_brier', 'M0_minus_ask_logloss'):
    rows.append(L.register_look(S2, RND, key, k[key]['effect'], k[key]['ci'], r['kalshi']['n_contracts']))
rows.append(L.register_look(S3, RND, 'close_resid_slope_on_adj', r['book']['slope'], r['book']['ci'], r['book']['n']))
out = {s: L.holm_adjust(s) for s in (S1, S2, S3)}
json.dump(out, open('holm_results.json', 'w'), indent=1)
for s, rs in out.items():
    print(s)
    for x in rs: print(f"  {x['variant']:28s} eff={x['effect']:+.5f} ci=[{x['ci'][0]:+.5f},{x['ci'][1]:+.5f}] p={x['p']:.4f} holm_p={x['holm_p']:.4f} holm_ci=[{x['holm_ci'][0]:+.5f},{x['holm_ci'][1]:+.5f}] {x['verdict']}")
    print('  looks', len(rs), 'closed', len(rs) >= 3)
L.render()
