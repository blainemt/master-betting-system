#!/usr/bin/env python3
"""Exp 257 audit: did Strategy Lab results use data/real_kalshi_combos.jsonl row_type=='leg_grades' rows as settlements or prices?
PAPER, read-only. Spec: exp256_SPEC_spread_filter.md (Exp 257 section; hash exp256_SHA256.txt).
Parts: (A) leg_grades vs clean (no-leg_grades) leg data on shared (ticket, market, side) instances; (B) which loggers/scripts' row filters let leg_grades rows through.
  python3 exp257_audit_leggrades.py  -> exp257_audit_results.json / exp257_audit_results.md"""
import os, sys, json, collections, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp217_lib as L
import exp258_noLG_loader as N
import exp239_nba_threes_tails as A9
ROOT = L.ROOT
rows_all = [json.loads(l) for l in open(os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')) if l.strip()]
lg_rows = [r for r in rows_all if r.get('row_type') == 'leg_grades']
lgl = {}
for r in lg_rows: lgl[r['ticker']] = r      # latest per ticker
clean = N.clean_latest()
res, _scal = A9.load_results(); _r2, _ = N.F.results()
for _k, _v in _r2.items(): res.setdefault(_k, _v)
out = dict(ts=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), n_rows_total=len(rows_all), n_leg_grades_rows=len(lg_rows), n_lg_tickers=len(lgl))
ga = [r.get('graded_at', '') for r in lg_rows]; out['lg_graded_at_min'] = min(ga); out['lg_graded_at_max'] = max(ga)
def inst(d, legs_key='legs'):
    o = {}
    for tk, r in d.items():
        for l in r['legs']: o.setdefault((tk, l['market_ticker'], l['side']), l)
    return o
LG = inst(lgl); CL = inst(clean)
out['tickets'] = dict(lg=len(lgl), clean=len(clean), both=len(set(lgl) & set(clean)), lg_only=len(set(lgl) - set(clean)), clean_only=len(set(clean) - set(lgl)))
out['instances'] = dict(lg=len(LG), clean=len(CL), both=len(set(LG) & set(CL)), lg_only=len(set(LG) - set(CL)), clean_only=len(set(CL) - set(LG)))
def uniq(I): return {(k[1], k[2]) for k in I}
out['unique_legs'] = dict(lg=len(uniq(LG)), clean=len(uniq(CL)), lg_only=len(uniq(LG) - uniq(CL)), clean_only=len(uniq(CL) - uniq(LG)))
def gm(t): 
    p = t.split('-'); return p[1] if len(p) > 1 else t
out['games'] = dict(lg=len({gm(k[1]) for k in LG}), clean=len({gm(k[1]) for k in CL}))
# outcome agreement vs public result
def pub(t, s):
    r = res.get(t); return None if r not in ('yes', 'no') else ('hit' if r == s else 'miss')
oa = collections.Counter()
for k, l in LG.items():
    p = pub(k[1], k[2]); lo = l.get('outcome')
    if p is None: oa['public_unavailable_lg_' + str(lo)] += 1
    elif lo in ('hit', 'miss'): oa['agree' if lo == p else 'DISAGREE'] += 1
    else: oa['lg_' + str(lo) + '_public_' + p] += 1
out['lg_outcome_vs_public'] = dict(oa)
# which outcomes are in LG but not independently settleable by public result cache
out['lg_graded_instances'] = sum(1 for l in LG.values() if l.get('outcome') in ('hit', 'miss'))
# price comparison on shared instances
eq = diff = 0; d_abs = []; lg_price_only = clean_price_only = both_none = 0; lg_only_price_unique = set()
for k in set(LG) & set(CL):
    a = LG[k].get('side_ask'); b = CL[k].get('side_ask')
    if a is not None and b is None: lg_price_only += 1; lg_only_price_unique.add((k[1], k[2]))
    elif a is None and b is not None: clean_price_only += 1
    elif a is None and b is None: both_none += 1
    else:
        if abs(a - b) < 1e-9: eq += 1
        else: diff += 1; d_abs.append(abs(a - b))
out['price_shared'] = dict(equal=eq, differ=diff, mean_abs_diff_c=round(100 * float(np.mean(d_abs)), 3) if d_abs else None, max_abs_diff_c=round(100 * float(max(d_abs)), 2) if d_abs else None, lg_price_only=lg_price_only, clean_price_only=clean_price_only, both_none=both_none, lg_price_only_unique_legs=len(lg_only_price_unique))
lgo = [k for k in LG if k not in CL]
out['lg_only_instances_with_price'] = sum(1 for k in lgo if LG[k].get('side_ask') is not None)
out['lg_with_price_total'] = sum(1 for l in LG.values() if l.get('side_ask') is not None); out['clean_with_price_total'] = sum(1 for l in CL.values() if l.get('side_ask') is not None)
out['model_fields'] = dict(lg_model_p=sum(1 for l in LG.values() if l.get('model_p') is not None), lg_p_cal=sum(1 for l in LG.values() if l.get('p_cal') is not None),
                           clean_model_p=sum(1 for l in CL.values() if l.get('model_p') is not None), clean_p_cal=sum(1 for l in CL.values() if l.get('p_cal') is not None),
                           lg_model_p_on_shared=sum(1 for k in set(LG) & set(CL) if LG[k].get('model_p') is not None), clean_model_p_on_shared=sum(1 for k in set(LG) & set(CL) if CL[k].get('model_p') is not None))
# legs-source: tickets whose leg lists differ
dl = 0
for tk in set(lgl) & set(clean):
    a = {(l['market_ticker'], l['side']) for l in lgl[tk]['legs']}; b = {(l['market_ticker'], l['side']) for l in clean[tk]['legs']}
    if a != b: dl += 1
out['tickets_with_different_leg_sets'] = dl
# (B) filter pass test: how many leg_grades rows pass each script's row filter
def START(): return '2026-11-28'
flt = {
  'exp176_forward_logger/exp177_idea226_logger (legs and ts_pt|placed_at>=START)': lambda r: bool(r.get('legs') and str(r.get('ts_pt') or r.get('placed_at') or '')[:10] >= '2026-11-20'),
  'exp177_v223a_rfq_tod_logger (legs and filled_allin_mult)': lambda r: bool(r.get('legs') and r.get('filled_allin_mult') and str(r.get('ts_pt') or '')[:10] >= '2026-11-20'),
  'exp183_v176b_ledger / exp211_freeze_gap8 (event==...)': lambda r: r.get('event') in ('missed_legs_final_regrade', 'accept_fill'),
  'exp248 (event is None and legs list)': lambda r: r.get('event') is None and isinstance(r.get('legs'), list),
  'exp215_ticket_calib/exp214 style (no filter, any row with legs)': lambda r: bool(r.get('legs')),
}
out['filter_pass'] = {k: sum(1 for r in lg_rows if f(r)) for k, f in flt.items()}
# row key check
out['lg_row_has_event_key'] = sum(1 for r in lg_rows if 'event' in r); out['lg_row_has_ts_pt'] = sum(1 for r in lg_rows if 'ts_pt' in r); out['lg_row_has_placed_at'] = sum(1 for r in lg_rows if 'placed_at' in r)
json.dump(out, open(os.path.join(H, 'exp257_audit_results.json'), 'w'), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
