#!/usr/bin/env python3
"""Exp 279 descriptive addendum: forward CBB totals OVER/UNDER split vs ladder P (Scout #271). Spec exp279_totals_side_addendum_SPEC.md. PAPER, read-only, DESCRIPTIVE ONLY, 0 cells in m.
  python3 research/strategy_lab/exp279_totals_side_addendum.py   (after exp278_veto.py score; run settle_status prewarm first)
Reads exp279_forward/frozen.jsonl read-only. Interim counts each cycle -> exp279_totals_side_addendum/score_log.jsonl; at the Exp 279 gate (>=10 tip dates AND >=150 vetoed legs) writes exp279_totals_side_addendum/LOOK.json once."""
import os, sys, json, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True
import numpy as np
import exp276_v324c as M
X, F, PT = M.X, M.F, M.E65.PT; ROOT = M.E65.ROOT
LEDGER = os.path.join(H, 'exp279_forward', 'frozen.jsonl'); OUTD = os.path.join(H, 'exp279_totals_side_addendum'); os.makedirs(OUTD, exist_ok=True)
GAP = 0.03; NEED = ('ticker', 'side', 'mkt', 'ask', 'model_p', 'cal_p', 'p_ladder', 'game', 'legdate')
def cbm(v, g):
    if not len(v): return None
    m, ci = X.boot_mean(v, g); return dict(mean_pp=round(100 * m, 2), CI95_game_pp=[round(100 * ci[0], 2), round(100 * ci[1], 2)])
def side_cell(S):
    if not S: return dict(n=0, note='no rows')
    g = [x['game'] for x in S]; dts = sorted({x['legdate'] for x in S})
    e = [x['e'] for x in S]; m, ci = X.boot_mean(e, g)
    o = dict(n=len(S), n_games=len(set(g)), date_min=dts[0], date_max=dts[-1], n_days=len(dts), flag='TOO SHORT' if len(dts) < 14 else '',
             hit=round(float(np.mean([x['y'] for x in S])), 4), mean_P_ladder=round(float(np.mean([x['p_ladder'] for x in S])), 4), mean_ask=round(float(np.mean([x['ask'] for x in S])), 4),
             mean_model_p=round(float(np.mean([x['model_p'] for x in S])), 4),
             hit_minus_P_ladder=cbm([x['y'] - x['p_ladder'] for x in S], g))
    o['hit_minus_model_p'] = cbm([x['y'] - x['model_p'] for x in S], g)
    C = [x for x in S if x['cal_p'] is not None]
    o['mean_cal_p'] = round(float(np.mean([x['cal_p'] for x in C])), 4) if C else None; o['n_with_cal_p'] = len(C)
    o['hit_minus_cal_p'] = cbm([x['y'] - x['cal_p'] for x in C], [x['game'] for x in C])
    o['e_at_ask_c'] = round(100 * m, 2); o['e_at_ask_CI95_game_c'] = [round(100 * ci[0], 2), round(100 * ci[1], 2)]
    return o
def main():
    import settle_status as SS
    now = F.now_pt(); today = datetime.datetime.now(PT).strftime('%Y-%m-%d')
    rows = [json.loads(l) for l in open(LEDGER)] if os.path.exists(LEDGER) else []
    missing = collections.Counter(k for r in rows for k in NEED if k not in r)
    out = dict(ts=now, label='DESCRIPTIVE ONLY, 0 cells in m', spec_sha256='3e82f3b7e116b1b24ac531976725489074ecdae5ece96d03509d639c016c6c5f', ledger_rows=len(rows), missing_fields=dict(missing),
               probs='model_p = tracker model_p (pre-calibration, cbb_track_travel); cal_p = tracker cal_p (cbb_rel calibrated); P_ladder = totals ladder fit P of the side')
    ok_rows = [r for r in rows if all(k in r for k in NEED) and r['legdate'] < today]
    res, voids = SS.load_known()
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): res.setdefault(r['ticker'], r['result'])
    need = sorted({x['ticker'] for x in ok_rows if x['ticker'] not in res and x['ticker'] not in voids})
    if need: SS.settle_status(need, res=res, voids=voids, label='exp279_totals_side_addendum')
    S = []; un = 0
    for x in ok_rows:
        r = res.get(x['ticker'])
        if r not in ('yes', 'no'): un += 1; continue
        y = 1.0 if r == x['side'] else 0.0; S.append(dict(x, y=y, e=X.e_leg(y, x['ask'])))
    nd = len({x['legdate'] for x in S}); nv = sum(1 for x in S if x.get('gap') is not None and x['gap'] >= GAP)
    gate = bool(nd >= 10 and nv >= 150) or os.path.exists(os.path.join(H, 'exp279_forward', 'LOOK.json'))
    out['exp279_gate'] = dict(n_dates_all_settled_frozen=nd, n_vetoed=nv, gate_met=gate, unsettled=un, rows_excluded_today_or_missing=len(rows) - len(ok_rows))
    T = [x for x in S if x['mkt'] == 'TOTAL']
    out['TOTAL_over_YES'] = side_cell([x for x in T if x['side'] == 'yes']); out['TOTAL_under_NO'] = side_cell([x for x in T if x['side'] == 'no']); out['TOTAL_both_reference'] = side_cell(T)
    out['mode'] = 'LOOK (Exp 279 gate met)' if gate else 'interim descriptive'
    if gate and not os.path.exists(os.path.join(OUTD, 'LOOK.json')): json.dump(out, open(os.path.join(OUTD, 'LOOK.json'), 'w'), indent=1, default=float)
    open(os.path.join(OUTD, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, indent=1, default=float))
if __name__ == '__main__': main()
