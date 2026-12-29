#!/usr/bin/env python3
"""Sweep 20 H14b: combo scalar-leg settlement replication (prereg_2026-12-09_sweep20_H14b_scalar_replication.md). Read-only, public API."""
import json, re, urllib.request, time, collections, os
ROOT = '/workspace/master-betting'; D = os.path.dirname(os.path.abspath(__file__))
txt = open(ROOT + '/data/real_kalshi_combos.jsonl').read() + open(ROOT + '/research/bankroll_scaling/safe_leg_requote_log.jsonl').read()
mves = sorted(set(re.findall(r'KXMVE[A-Z]*-[A-Z0-9]+-[A-Z0-9]+', txt))); del txt
def get(ts):
    out = {}
    for i in range(0, len(ts), 100):
        url = 'https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers=' + ','.join(ts[i:i+100])
        d = {'markets': []}
        for a in range(4):
            try: d = json.load(urllib.request.urlopen(url, timeout=40)); break
            except Exception: time.sleep(3)
        for m in d.get('markets', []): out[m['ticker']] = m
        time.sleep(0.2)
    return out
M = get(mves)
legs = sorted({L.get('market_ticker') for m in M.values() for L in (m.get('mve_selected_legs') or []) if L.get('market_ticker')})
LG = get(legs)
f = lambda x: float(x) if x not in (None, '') else None
clean, contra, lost_ok, n_scalar_combos, scal_legs = [], [], 0, 0, []
for t, m in M.items():
    if m.get('status') != 'finalized': continue
    sel = m.get('mve_selected_legs') or []
    if not sel or any(L.get('market_ticker') not in LG for L in sel): continue
    sc, lost = [], False
    for L in sel:
        lm = LG[L['market_ticker']]; side = (L.get('side') or 'yes').lower(); r = lm.get('result')
        if r == 'scalar': sc.append((L['market_ticker'], side, f(lm.get('settlement_value_dollars'))))
        elif r in ('yes', 'no'): lost = lost or (r != side)
        else: lost = None; break
    if lost is None or not sc: continue
    n_scalar_combos += 1; scal_legs += sc
    sv = f(m.get('settlement_value_dollars'))
    if lost:
        if (sv or 0) < 0.005 and m.get('result') == 'no': lost_ok += 1
        else: contra.append(dict(ticker=t, kind='lost_leg_but_paid', result=m.get('result'), sv=sv, scalar=sc))
        continue
    pred = 1.0
    for _, side, v in sc: pred *= (v if side == 'yes' else 1 - v)
    row = dict(ticker=t, n_legs=len(sel), result=m.get('result'), sv=sv, pred=round(pred, 4), scalar=sc, close_time=m.get('close_time'))
    (clean if sv is not None and abs(sv - pred) <= 0.01 else contra).append(row)
out = dict(mve_logged=len(mves), mve_fetched=len(M), legs_fetched=len(LG), finalized_with_scalar_leg=n_scalar_combos,
           lost_leg_settled_zero=lost_ok, clean_cases=clean, contradictions=contra,
           clean_with_no_side=sum(1 for c in clean if any(s == 'no' for _, s, _ in c['scalar'])),
           scalar_leg_sides=dict(collections.Counter(s for _, s, _ in scal_legs)))
json.dump(out, open(os.path.join(D, 'sweep20_H14b_results.json'), 'w'), indent=1)
print(json.dumps({k: v for k, v in out.items() if k not in ('clean_cases', 'contradictions')}))
for c in clean: print('CLEAN', c)
for c in contra[:10]: print('CONTRA', c)
