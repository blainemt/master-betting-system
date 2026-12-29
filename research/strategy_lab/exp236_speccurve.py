#!/usr/bin/env python3
"""Exp 236 (IDEA-308): 36-spec curve for the exp233 veto (2 p sources x 3 universes x 2 per-game rules x 3 gaps). Spec exp236_SPEC_speccurve.md (hash in exp236_SHA256.txt). PAPER, read-only.   python3 exp236_speccurve.py score"""
import os, sys, json, itertools
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp233_placed_veto as P
import exp235_promoted_demoted as E
F = X.F; M_BEFORE = 3912
SRC = ['model_p', 'cal_p']; UNI = ['U1_all', 'U2_p_ge_80', 'U3_ask_80_99']; RULE = ['all_legs', 'one_per_game']; GAP = [0.02, 0.03, 0.05]
def score():
    G, diag, nget = E.placed_set(); out = dict(spec='exp236_SPEC_speccurve.md', run_at=F.now_pt(), n_specs=0, n_settled_placed_legs=len(G), window=P.IN, rows=[])
    for s, u, r, g in itertools.product(SRC, UNI, RULE, GAP):
        S = [x for x in G if x[s] is not None]
        if u == 'U2_p_ge_80': S = [x for x in S if x[s] >= 0.80 - 1e-9]
        elif u == 'U3_ask_80_99': S = [x for x in S if 0.80 - 1e-9 <= x['ask'] <= 0.99 + 1e-9]
        V = [x for x in S if x[s] - x['ask'] >= g - 1e-9]; K = [x for x in S if x[s] - x['ask'] < g - 1e-9]
        if r == 'one_per_game': V, K = E.opg(V), E.opg(K)
        row = dict(spec=f'{s}|{u}|{r}|{int(round(g*100))}pp', p_source=s, universe=u, rule=r, gap_pp=int(round(g * 100)), n_kept=len(K), n_vetoed=len(V))
        if len(K) < 10 or len(V) < 10: row.update(defined=False, diff_c=None, ci=None)
        else:
            dd, dc = X.boot_diff([x['e'] for x in K], [x['game'] for x in K], [x['e'] for x in V], [x['game'] for x in V])
            allx = K + V; ds = sorted({x['legdate'] for x in allx})
            row.update(defined=True, diff_c=X.pp(dd), ci=[X.pp(dc[0]), X.pp(dc[1])], games_kept=len({x['game'] for x in K}), games_vetoed=len({x['game'] for x in V}), kept_e_c=X.pp(np.mean([x['e'] for x in K])), vetoed_e_c=X.pp(np.mean([x['e'] for x in V])),
                       date_min=ds[0], date_max=ds[-1], n_days=len(ds), flag='TOO SHORT (n_days<14)' if len(ds) < 14 else 'ok')
        out['rows'].append(row)
    n = len(out['rows']); out['n_specs'] = n; assert n == 36
    same = sum(1 for r in out['rows'] if r['defined'] and r['diff_c'] > 0); opp = sum(1 for r in out['rows'] if r['defined'] and r['diff_c'] < 0); clr = sum(1 for r in out['rows'] if r['defined'] and r['ci'][0] > 0); und = sum(1 for r in out['rows'] if not r['defined'])
    dv = [r['diff_c'] for r in out['rows'] if r['defined']]
    out['summary'] = dict(n_specs=n, n_undefined=und, n_same_sign_positive=same, n_opposite_sign=opp, n_CI_lower_gt0=clr, share_same_sign=round(same / n, 4), share_opposite=round(opp / n, 4), share_CI_gt0=round(clr / n, 4), median_diff_c=float(np.median(dv)) if dv else None, min_diff_c=min(dv) if dv else None, max_diff_c=max(dv) if dv else None)
    ref = next(r for r in out['rows'] if r['spec'] == 'model_p|U1_all|all_legs|3pp'); out['reference_exp233_spec'] = ref
    ok = out['summary']['share_same_sign'] >= 0.75 and out['summary']['share_CI_gt0'] >= 0.25
    out['verdict'] = 'FREEZE-WORTHY (>=75% same sign AND >=25% CI>0)' if ok else 'NOT freeze-worthy (needs >=75% same sign AND >=25% CI>0)'
    out['m'] = dict(cells=n, m_before_this_exp=M_BEFORE)
    json.dump(out, open(os.path.join(H, 'exp236_speccurve_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 236 spec curve ({out['run_at']}); window {P.IN}; placed settled legs {len(G)}", f"summary {out['summary']}", f"VERDICT: {out['verdict']}", f"reference exp233 spec: {ref}", '', '| spec | n kept/vetoed | kept e | vetoed e | KEPT-VETOED c | game CI | days |', '|---|---|---|---|---|---|---|']
    for r in out['rows']:
        t.append(f"| {r['spec']} | {r['n_kept']}/{r['n_vetoed']} | " + (f"{r['kept_e_c']:+.2f} | {r['vetoed_e_c']:+.2f} | {r['diff_c']:+.2f} | [{r['ci'][0]:+.2f}, {r['ci'][1]:+.2f}] | {r['n_days']} TOO SHORT |" if r['defined'] else 'UNDEFINED | | | | |'))
    open(os.path.join(H, 'exp236_speccurve_results.md'), 'w').write('\n'.join(t) + '\n'); print(json.dumps(out['summary']), out['verdict'])
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'score': score()
    else: print(__doc__)
