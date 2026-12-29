#!/usr/bin/env python3
"""Exp 153 part B2 = IDEA-184 per receipt: after-fee fill share (actual; and leave-one-day-out predicted) x fee-free leg factor h^n
(h = .9841 Exp 87 pool; and .9846 book) = honest EV per $1 all-in. Fee is inside the fill share (all-in). Bookkeeping only. PAPER/OFFLINE."""
import os, json, math
H = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(H, 'exp153_rungs_h2h_results.json')))['receipts_lodo']['rows']
out = []
for r in d:
    n = r['n_legs']
    if not n: out.append(dict(r, EV_actual_h09841=None, note='n_legs not on receipt')); continue
    out.append(dict(r, real_mult=round(r['posted'] * r['actual'], 1), EV_actual_h09841=round(r['actual'] * 0.9841 ** n, 4), EV_lodo_h09841=round(r['pred_lodo'] * 0.9841 ** n, 4)))
json.dump(out, open(os.path.join(H, 'exp153_idea184_receipts.json'), 'w'), indent=1)
for r in out: print(r.get('tag'), r['day'], r['n_legs'], r['posted'], r['actual'], r.get('real_mult'), r.get('EV_actual_h09841'), r.get('EV_lodo_h09841'))
