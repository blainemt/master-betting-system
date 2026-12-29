#!/usr/bin/env python3
"""Exp 177 / V-223a ADDENDUM logger (separate file; exp176_forward_logger.py is frozen and untouched). LOGGING ONLY.
Run ONCE per cycle, no daemon. READ-ONLY on data/real_kalshi_combos.jsonl. No network, no RFQ, no order.
Appends to exp177_v223a_rfq_tod_log.jsonl one line per filled receipt ticket (latest row per ticket), with RFQ time of day (PT), quote age, posted vs filled multiple.
LIMITATION (frozen): the receipts file holds ACCEPTED fills only. Declined or unanswered RFQs are not in it, so this logs time-of-day of fills, not of quote availability; any look is descriptive and selection-biased."""
import os, json, datetime
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'
LOG = os.environ.get('F177V_LOG', f'{SD}/exp177_v223a_rfq_tod_log.jsonl'); START = os.environ.get('F177V_START', '2026-12-01')
def hr(s):
    try: d = datetime.datetime.fromisoformat(s); return round(d.hour + d.minute / 60, 2)
    except Exception: return None
cur = {}
for l in open(f'{R}/data/real_kalshi_combos.jsonl'):
    r = json.loads(l)
    if r.get('legs') and r.get('filled_allin_mult') and str(r.get('ts_pt') or '')[:10] >= START: cur[r.get('ticker') or r.get('market_ticker') or r.get('order_id')] = r
prev = {}
if os.path.exists(LOG):
    for l in open(LOG): d = json.loads(l); prev[d['ticket']] = d
new = []
for k, r in cur.items():
    cq = r.get('chosen_quote') or {}
    rec = dict(ticket=k, tag=r.get('tag'), label=r.get('label'), night=str(r['ts_pt'])[:10], ts_rfq_pt=r.get('ts_rfq'), rfq_hour_pt=hr(r.get('ts_rfq') or ''), ts_pt=r['ts_pt'], fill_hour_pt=hr(r['ts_pt']),
               quote_age_s=r.get('quote_age_s'), n_legs=r.get('n_legs'), target_multiple=r.get('target_multiple'), rfq_target_cost=r.get('tc'), posted_mult=r.get('posted_mult'), filled_allin_mult=r.get('filled_allin_mult'),
               R=round(float(r['filled_allin_mult']) / float(r['posted_mult']), 5) if r.get('posted_mult') else None, pct_of_posted_quote=r.get('pct_of_posted_quote'), stake_allin=r.get('stake_allin'),
               quote_contracts_fp=cq.get('contracts_fp') if isinstance(cq, dict) else None)
    key = {x: rec[x] for x in ('ts_rfq_pt', 'ts_pt', 'quote_age_s', 'posted_mult', 'filled_allin_mult', 'stake_allin')}
    if k not in prev or {x: prev[k].get(x) for x in key} != key: new.append(rec | dict(logged_pt=datetime.datetime.now().astimezone().isoformat(timespec='seconds')))
if new:
    with open(LOG, 'a') as f:
        for rec in sorted(new, key=lambda x: x['ts_pt']): f.write(json.dumps(rec) + '\n')
print(f'V-223a: receipts since {START}: {len(cur)}; new/changed lines: {len(new)}; log lines: {sum(1 for _ in open(LOG)) if os.path.exists(LOG) else 0}')
