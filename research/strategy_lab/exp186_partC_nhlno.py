"""Exp 186 Part C: V-217b drag of NHL NO legs on joint P. Spec exp186_SPEC_exploratory.md (hashed first). Arithmetic on stored Exp 184 scout-173 gaps + Dec receipts. Read-only."""
import sys, json, math, collections
import numpy as np
sys.path.insert(0, '/workspace/master-betting/research/strategy_lab')
import exp186_lib as L
SD = L.SD
# Exp 184 log, scout-173 KALSHI NHL block (U1 S-2h candles Nov 6-Dec 1, 173 games, NOT clustered, before fees)
BANDS = {'NO .50-.80': dict(lo=.50, hi=.80, n=6912, hit=.661, ask=.668), 'NO .80-.90': dict(lo=.80, hi=.90, n=4090, hit=.835, ask=.850), 'NO .90-.99 (ref)': dict(lo=.90, hi=.99, n=6751, hit=.934, ask=.944)}
GAP = {'NO .50-.80': .0069, 'NO .80-.90': .0150, 'NO .90-.99 (ref)': .0100}   # parent-stated 0.69-1.50pp; log rounds hit/ask to 3dp
out = dict(spec_sha256=open(f'{SD}/exp186_SHA256_spec.txt').read().split()[0], source='EXPERIMENT_LOG.md Exp 184 scout-173 KALSHI NHL block (a0d0b48e3); pre-fee, unclustered, 173 games Nov 6-Dec 1 2026 (n_days 26)')
b = {}
for k, v in BANDS.items():
    se = math.sqrt(v['hit'] * (1 - v['hit']) / v['n']); g = GAP[k]
    b[k] = dict(n=v['n'], hit=v['hit'], ask=v['ask'], gap_ask_minus_hit_used=g, gap_from_rounded_log=round(v['ask'] - v['hit'], 4), binomial_se=round(se, 4), gap_CI95_unclustered=[round(g - 1.96 * se, 4), round(g + 1.96 * se, 4)], CI_excludes_0=bool(g - 1.96 * se > 0 or g + 1.96 * se < 0),
                note='binomial SE on the hit rate only (ignores clustering by game and any ask noise): understates the real uncertainty')
out['bands'] = b
def mult(a, g): return (a - g) / a
per_leg = {}
for a in (.55, .65, .75, .80, .85, .89):
    k = 'NO .50-.80' if a < .80 else 'NO .80-.90'; g = GAP[k]; per_leg[str(a)] = dict(band=k, gap=g, P_mult=round(mult(a, g), 5), joint_P_cost_pct=round(100 * (1 - mult(a, g)), 3))
out['per_leg_cost'] = per_leg
tick = {}
for a in (.65, .85):
    k = 'NO .50-.80' if a < .80 else 'NO .80-.90'; g = GAP[k]
    tick[str(a)] = {str(kk): dict(P_mult=round(mult(a, g) ** kk, 4), drag_pct=round(100 * (1 - mult(a, g) ** kk), 2)) for kk in (1, 3, 5, 10, 20)}
out['ticket_drag_by_k_NHL_NO_legs'] = tick
# sensitivity: flat gap applied to every NHL NO leg at the band ends
out['sensitivity_flat_gap'] = {f'g={g}': {str(a): {str(kk): round(100 * (1 - mult(a, g) ** kk), 2) for kk in (1, 5, 10)} for a in (.65, .85)} for g in (.0069, .0150)}
# actual Dec 2-3 tickets
P = {n: L.Pool(n) for n in ('2026-12-02', '2026-12-03')}
rows = []; ek = {'2026-12-02': [], '2026-12-03': []}
for x in L.TM:
    if x['night'] not in P or len(x['legs']) < 5 or not x['m']: continue
    Pn = P[x['night']]; idx = {t: i for i, t in enumerate(Pn.L)}
    tick_ = [idx[l] for l in x['legs'] if l in idx]
    if len(tick_) != len(x['legs']): continue
    nhl = [i for i in tick_ if Pn.L[i][0].startswith('KXNHL') and Pn.L[i][1] == 'no']
    mu_p = 1.0; mu_ref = 1.0; mu_lo = 1.0; mu_hi = 1.0
    for i in nhl:
        a = float(Pn.ask[i]); mu_lo *= mult(a, .0069); mu_hi *= mult(a, .0150)
        if a < .80: mu_p *= mult(a, GAP['NO .50-.80'])
        elif a < .90: mu_p *= mult(a, GAP['NO .80-.90'])
        else: mu_ref *= mult(a, GAP['NO .90-.99 (ref)'])
    ev = x['m'] * L.ticket_P(Pn, tick_, 'cal_cap', 'typed') if nhl else x['m'] * L.ticket_P(Pn, tick_, 'cal_cap', 'typed')
    rows.append(dict(night=x['night'], tag=x['tag'], n=len(tick_), k_nhl_no=len(nhl), asks_nhl_no=[round(float(Pn.ask[i]), 2) for i in nhl][:12], fill=round(x['m'], 1), EV_typed_cc=round(ev, 4), mult_primary_05_09=round(mu_p, 4), mult_incl_090_ref=round(mu_p * mu_ref, 4), mult_all_g0069=round(mu_lo, 4), mult_all_g0150=round(mu_hi, 4),
                     EV_lost_primary=round(ev * (1 - mu_p), 4), EV_lost_g0069=round(ev * (1 - mu_lo), 4), EV_lost_g0150=round(ev * (1 - mu_hi), 4)))
out['tickets'] = rows
for nt in P:
    S = [r for r in rows if r['night'] == nt]; H = [r for r in S if r['k_nhl_no'] > 0]
    out[f'summary_{nt}'] = dict(date_min=nt, date_max=nt, n_days=1, n_tickets=len(S), n_with_nhl_no=len(H), k_median_among_with=float(np.median([r['k_nhl_no'] for r in H])) if H else 0, k_max=max([r['k_nhl_no'] for r in H], default=0),
                                mean_drag_pct_primary_all_tickets=round(100 * float(np.mean([1 - r['mult_primary_05_09'] for r in S])), 3), mean_drag_pct_primary_with_nhl_no=round(100 * float(np.mean([1 - r['mult_primary_05_09'] for r in H])), 3) if H else 0,
                                mean_drag_pct_g0069_with=round(100 * float(np.mean([1 - r['mult_all_g0069'] for r in H])), 3) if H else 0, mean_drag_pct_g0150_with=round(100 * float(np.mean([1 - r['mult_all_g0150'] for r in H])), 3) if H else 0,
                                mean_EV_cc=round(float(np.mean([r['EV_typed_cc'] for r in S])), 4), mean_EV_lost_per_dollar_primary=round(float(np.mean([r['EV_lost_primary'] for r in S])), 4), mean_EV_lost_per_dollar_g0150=round(float(np.mean([r['EV_lost_g0150'] for r in S])), 4), n_games=len({L.parse(t)['game'] for x in L.TM if x['night'] == nt for t, _ in x['legs']}))
# NHL NO eligible leg asks in pools
out['nhl_no_eligible_ask_dist'] = {nt: dict(n=int(sum(1 for i in range(P[nt].n) if P[nt].cu[i] >= .8 and P[nt].fam[i] == 'NHL' and P[nt].L[i][1] == 'no')), asks_quantiles=[round(float(v), 3) for v in np.percentile([P[nt].ask[i] for i in range(P[nt].n) if P[nt].cu[i] >= .8 and P[nt].fam[i] == 'NHL' and P[nt].L[i][1] == 'no'], [10, 50, 90])] if any(P[nt].fam[i] == 'NHL' and P[nt].L[i][1] == 'no' and P[nt].cu[i] >= .8 for i in range(P[nt].n)) else None) for nt in P}
out['label'] = 'TOO SHORT (2 receipt nights); gaps are pre-fee, unclustered, 26 days of candles; the .50-.80 gap CI includes 0 on a binomial basis; NO CI on the joint-P cost beyond that.'
json.dump(out, open(f'{SD}/exp186_partC_nhlno_results.json', 'w'), indent=1, default=str)
for k in ('bands', 'per_leg_cost', 'ticket_drag_by_k_NHL_NO_legs', 'summary_2026-12-02', 'summary_2026-12-03', 'nhl_no_eligible_ask_dist'): print(k, json.dumps(out[k], default=str)[:1500], flush=True)
