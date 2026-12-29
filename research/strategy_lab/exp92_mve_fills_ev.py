#!/usr/bin/env python3
"""Exp 92 (LARGE_PARLAY_EDGE E1): real-money MVE combo fills -> realized EV per $1 all-in, by payout bucket/window,
plus break-even lift (lambda) bounds.  Read-only on data/real_kalshi_combos.jsonl + legs files.  Paper-only analysis."""
import json, collections, re, os, sys, math, numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from lpe_common import *

rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl'))]
tk = lambda r: r.get('market_ticker') or r.get('ticker')
by = collections.defaultdict(list)
for r in rows:
    if 'KXMVE' in str(tk(r)): by[tk(r)].append(r)
graded = {}
try:
    for x in json.load(open(os.path.join(ROOT, 'research/strategy_lab/real_legs_graded.json'))):
        graded.setdefault(x['file'], []).append(x)
except Exception: pass

def nlegs_of(v):
    for r in v:
        for k in ('n_legs', 'size'):
            if isinstance(r.get(k), int) and r[k] > 0: return r[k]
        if isinstance(r.get('legs'), list): return len(r['legs'])
        if isinstance(r.get('legs'), int): return r['legs']
        m = re.search(r'(\d+)leg', str(r.get('id') or r.get('ref_id') or ''))
        if m: return int(m.group(1))
        lf = r.get('legs_file')
        if lf and os.path.exists(os.path.join(ROOT, lf)):
            try:
                d = json.load(open(os.path.join(ROOT, lf))); d = d if isinstance(d, list) else d.get('legs', [])
                return len(d)
            except Exception: pass
    return None

def day_of(v):
    for r in v:
        for k in ('placed_at', 'ts_pt'):
            if r.get(k): return r[k][:10]
    for r in v:
        for k in ('settled_time', 'closed_time', 'graded_at'):
            if r.get(k): return r[k][:10]
    return None

T = []
for t, v in by.items():
    sett = [r for r in v if r.get('event') == 'settlement' and r.get('result') in ('yes', 'no')]
    if not sett: continue
    res = set(r['result'] for r in sett)
    if len(res) > 1: print('CONFLICT', t); continue
    res = res.pop()
    s = max(sett, key=lambda r: (r.get('contracts') or 0))
    contracts = float(s.get('contracts') or 0); stake = s.get('stake')
    fills = {}
    for r in v:
        if r.get('event') in ('settlement', 'close'): continue
        if r.get('contracts') and r.get('cost') is not None:
            fills[r.get('order_id') or r.get('id')] = r
    fsum_c = sum(r['contracts'] for r in fills.values()); fsum_s = sum((r.get('cost') or 0) + (r.get('fees') or 0) for r in fills.values())
    if fills and contracts and abs(fsum_c - contracts) / contracts < 0.02:
        stake = fsum_s; contracts = fsum_c; src = 'fills'
    else:
        src = 'settlement_row'
    if not stake or not contracts: continue
    close = [r for r in v if r.get('event') == 'close']
    cashed = max(close, key=lambda r: r.get('closed_time') or '') if close else None
    side = s.get('side') or 'yes'
    if side != 'yes': continue
    payout_hold = contracts if res == 'yes' else 0.0
    realized_pnl = cashed['pnl'] if cashed else payout_hold - stake
    d = day_of(v)
    T.append(dict(ticker=t, day=d, contracts=contracts, stake=float(stake), c=float(stake) / contracts, mult=contracts / float(stake),
                  won=res == 'yes', pnl_hold=payout_hold - float(stake), pnl_realized=realized_pnl, cashed=bool(cashed), n_legs=nlegs_of(v), src=src,
                  prod_ask=next((r['prod_ask'] for r in v if r.get('prod_ask')), None)))
print('settled MVE tickets', len(T), 'wins', sum(t['won'] for t in T), 'days None', sum(t['day'] is None for t in T))

def summarize(sub, name):
    if not sub: return dict(name=name, n=0)
    S = sum(t['stake'] for t in sub); P = sum(t['pnl_hold'] + t['stake'] for t in sub)
    wins = sum(t['won'] for t in sub); cs = [t['c'] for t in sub]
    ev = P / S - 1
    ci = boot_cluster([(t['stake'], t['pnl_hold']) for t in sub], [t['day'] for t in sub],
                      lambda s: sum(a[1] for a in s) / sum(a[0] for a in s))
    exp_hits_breakeven = sum(cs)
    out = dict(name=name, n=len(sub), wins=wins, stake=round(S, 2), payout=round(P, 2), ev_per_dollar=round(ev, 4), ev_ci95_day_cluster=[round(x, 4) for x in ci],
               breakeven_expected_wins=round(exp_hits_breakeven, 2), median_mult=round(float(np.median([t['mult'] for t in sub])), 1),
               realized_pnl_incl_cashouts=round(sum(t['pnl_realized'] for t in sub), 2),
               **holdout_line([t['day'] for t in sub if t['day']], None, name))
    if len(sub) >= 5:
        out['lambda_upper95'] = round(pb_lambda_upper(cs, wins), 3)   # max plausible (true hit rate / break-even hit rate); EV_upper = lambda-1
        out['ev_upper95_via_lambda'] = round(out['lambda_upper95'] - 1, 3)
        out['p_wins_ge_obs_if_EV_zero'] = None
        rng = np.random.default_rng(1); U = rng.random((20000, len(cs)))
        out['p_wins_le_obs_if_EV_zero'] = round(float(np.mean((U < np.array(cs)).sum(1) <= wins)), 4)
    return out

def win_of(t):
    d = t['day']
    if d is None: return 'unk'
    if d < '2026-11-06': return 'oct_pre_freeze'
    if '2026-11-28' <= d <= '2026-11-29': return 'barred_nov28_29'
    if d <= '2026-11-20': return 'train_nov06_20'
    return 'holdout_nov21_27_30_dec01'
for t in T: t['win'] = win_of(t)
R = {'all': summarize(T, 'all settled MVE tickets')}
R['by_window'] = {w: summarize([t for t in T if t['win'] == w], w) for w in sorted(set(t['win'] for t in T))}
bk = lambda t: '<50x' if t['mult'] < 50 else ('50-1000x' if t['mult'] <= 1000 else '>1000x')
R['by_mult'] = {b: summarize([t for t in T if bk(t) == b], b) for b in ['<50x', '50-1000x', '>1000x']}
R['large_50_1000x_by_window'] = {w: summarize([t for t in T if bk(t) == '50-1000x' and t['win'] == w], '50-1000x ' + w) for w in sorted(set(t['win'] for t in T))}
R['large_50x_plus_all'] = summarize([t for t in T if t['mult'] >= 50], '>=50x all')
R['large_50x_plus_ex_barred'] = summarize([t for t in T if t['mult'] >= 50 and t['win'] != 'barred_nov28_29'], '>=50x ex barred')
R['wins_list'] = [dict(ticker=t['ticker'], day=t['day'], mult=round(t['mult'], 2), n_legs=t['n_legs'], stake=round(t['stake'], 2)) for t in T if t['won']]
# fee math from fills: fee/cost vs 0.07*(1-p)
fm = []
for t, v in by.items():
    for r in v:
        if r.get('event') in ('settlement', 'close') or not (r.get('contracts') and r.get('cost') and r.get('fees') is not None): continue
        p = r['cost'] / r['contracts']; fm.append((p, r['fees'], 0.07 * r['contracts'] * p * (1 - p), r['contracts'], r['cost']))
fm = np.array(fm)
R['fee_check'] = dict(n=len(fm), max_abs_err_dollars=float(np.max(np.abs(fm[:, 1] - fm[:, 2]))), mean_fee_over_cost=float(np.mean(fm[:, 1] / fm[:, 4])),
                      frac_within_0p005=float(np.mean(np.abs(fm[:, 1] - fm[:, 2]) < 0.005)))
json.dump(dict(results=R, table=T), open(os.path.join(os.path.dirname(__file__), 'exp92_mve_fills_results.json'), 'w'), indent=1, default=str)
for k in ['all']: print(json.dumps(R[k], indent=1))
for k, v in R['by_window'].items(): print(k, json.dumps(v))
for k, v in R['by_mult'].items(): print(k, json.dumps(v))
print('>=50x', json.dumps(R['large_50x_plus_all'])); print('>=50x ex barred', json.dumps(R['large_50x_plus_ex_barred']))
print(R['wins_list']); print(R['fee_check'])
