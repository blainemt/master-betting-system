#!/usr/bin/env python3
"""Exp 250: IDEA-317 NBA YES lean by last-snapshot spread (+ V-317a rebounds). Spec exp250_SPEC_nba_yes_spread.md. PAPER, read-only.  python3 exp250_nba_yes_spread.py score"""
import os, sys, json, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp239_nba_threes_tails as A9
import exp240_nba_yes_lean as E
class Reg: n = 0
def sb(x): c = int(round(100 * (x['ask'] - x['bid']))); return '1c' if c <= 1 else ('2c' if c == 2 else '3c+')
def cl(S, label, f):
    Reg.n += 1
    if not S: return dict(label=label, n=0)
    g = [x['game'] for x in S]; dd = [x['legdate'] for x in S]; v = [f(x) for x in S]; m, cg = X.boot_mean(v, g); _, cd = X.boot_mean(v, dd)
    return dict(label=label, n=len(S), n_games=len(set(g)), date_min=min(dd), date_max=max(dd), n_days=len(set(dd)), flag='TOO SHORT (n_days<14)' if len(set(dd)) < 14 else 'ok', hit=round(float(np.mean([x['y'] for x in S])), 4), mid=round(float(np.mean([x['mid'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4), value=X.pp(m), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], CI95_date=[X.pp(cd[0]), X.pp(cd[1])])
def score():
    Reg.n = 0; res, scal = A9.load_results(); U, d = E.universe(E.NBA, E.STATS); S, miss = E.settle(U, res); lead = {r['ticker']: r['lead_h'] for r in d['legs']}
    for x in S: x['lead_h'] = lead.get(x['ticker']); x['sb'] = sb(x)
    hm = lambda x: x['y'] - x['mid']; ee = lambda x: x['e']; out = dict(spec='exp250_SPEC_nba_yes_spread.md', run_at=datetime.datetime.now(A9.PT).isoformat(timespec='seconds'), n_settled=len(S), unsettled_or_scalar=miss, spread_counts={b: sum(1 for x in S if x['sb'] == b) for b in ('1c', '2c', '3c+')})
    for nm, W in (('pooled', S), ('V317a_rebounds', [x for x in S if E.STATS[x['series']] == 'rebounds'])):
        o = {}
        for b in ('1c', '2c', '3c+'):
            for per in ('ALL', 'H1', 'H2'):
                Z = [x for x in W if x['sb'] == b and (per == 'ALL' or x['half'] == per)]
                o[f'{b}|{per}'] = dict(hit_minus_mid_pp=cl(Z, f'{nm} {b} {per} hit-mid', hm), e_c=cl(Z, f'{nm} {b} {per} e', ee))
        out[nm] = o
    A = [x for x in S if x['sb'] == '1c']; B = [x for x in S if x['sb'] == '3c+']; Reg.n += 1
    dd, cg = X.boot_diff([hm(x) for x in A], [x['game'] for x in A], [hm(x) for x in B], [x['game'] for x in B]); out['contrast_1c_minus_3cplus_hit_minus_mid_pp'] = dict(diff=X.pp(dd), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], n_a=len(A), n_b=len(B))
    sc = []
    for ld in (3, 6):
        for st in ('all4', 'no_threes'):
            for tight in ('1c', '<=2c'):
                for lo in (0.80, 0.85):
                    Z = [x for x in S if x['half'] == 'H2' and x['lead_h'] is not None and x['lead_h'] <= ld and (st == 'all4' or E.STATS[x['series']] != 'threes') and (x['sb'] == '1c' if tight == '1c' else x['sb'] in ('1c', '2c')) and x['mid'] >= lo - 1e-9]
                    r = cl(Z, f'spec H2 e lead<={ld}h {st} {tight} mid>={lo}', ee); r.update(lead=ld, stats=st, tight=tight, lo=lo); sc.append(r)
    pos = sum(1 for r in sc if r.get('n') and r['value'] > 0); clr = sum(1 for r in sc if r.get('n') and r['CI95_game'][0] > 0)
    out['spec_curve'] = dict(specs=sc, share_positive=round(pos / len(sc), 3), share_CI_lower_gt0=round(clr / len(sc), 3), freeze_worthy=bool(pos / len(sc) >= 0.75 and clr / len(sc) >= 0.25))
    p = out['pooled']['1c|H2']['e_c']; out['verdict'] = 'PASS' if (p.get('n') and p['value'] > 0 and p['CI95_game'][0] > 0 and out['spec_curve']['freeze_worthy']) else 'NOT PASS'; out['m'] = dict(cells=Reg.n)
    json.dump(out, open(os.path.join(H, 'exp250_nba_yes_spread_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 250 ({out['run_at']}) NBA YES by spread; cells {Reg.n}; verdict {out['verdict']}", f"settled {len(S)}, spread counts {out['spread_counts']}"]
    for nm in ('pooled', 'V317a_rebounds'):
        for k, v in out[nm].items():
            a, b = v['hit_minus_mid_pp'], v['e_c']
            t.append(f"- {nm} {k}: n {a.get('n')} games {a.get('n_games')} {a.get('date_min')}..{a.get('date_max')} days {a.get('n_days')} | hit-mid {a.get('value')} g{a.get('CI95_game')} d{a.get('CI95_date')} | e {b.get('value')} g{b.get('CI95_game')} d{b.get('CI95_date')} | ask {b.get('ask')}")
    t += [f"- contrast 1c-3c+ hit-mid {out['contrast_1c_minus_3cplus_hit_minus_mid_pp']}", f"- spec curve positive {out['spec_curve']['share_positive']} CI>0 {out['spec_curve']['share_CI_lower_gt0']} freeze-worthy {out['spec_curve']['freeze_worthy']}"]
    t += [f"  - {r['label']}: n {r.get('n')} e {r.get('value')} g{r.get('CI95_game')}" for r in sc]
    open(os.path.join(H, 'exp250_nba_yes_spread_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
if __name__ == '__main__':
    score() if len(sys.argv) > 1 and sys.argv[1] == 'score' else print(__doc__)
