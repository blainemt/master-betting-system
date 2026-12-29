#!/usr/bin/env python3
"""Exp 262 forward SHADOW (paper, read-only): Scout #254 market-offset residual quartile rule, frozen weights + train-derived cutoffs.
Frozen params: exp262_forward/frozen_model.json (hash in exp259_SHA256.txt). Universe: tracker near-tip legs (last row per (ticker, side), 0<lead<=3h), leg date >= 2026-12-10,
settled in research/forward_tracker/results.jsonl, 0.03<mid<0.97, mid>=0.75. Arms: TOP (q >= cut_hi), BOTTOM (q <= cut_lo), q = p_model - mid.
LOOK GATE (one look): >= 14 distinct leg dates AND >= 300 legs in each arm. PASS iff TOP-BOTTOM e (fee-adj at the ask) game-cluster 95% CI lower > 0; KILL iff point <= 0; else INCONCLUSIVE (one extension to 28 dates, then stop).
  python3 exp262_forward.py freeze_params   (run once, 1:2x PM PT Dec 9)
  python3 exp262_forward.py score           (each cycle; appends exp262_forward/score_log.jsonl; writes LOOK file once the gate is met)"""
import os, sys, json, hashlib
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp259_batch as Bt
X, F, L = Bt.X, Bt.F, Bt.L
D = os.path.join(H, 'exp262_forward'); FP = os.path.join(D, 'frozen_model.json'); LOG = os.path.join(D, 'score_log.jsonl'); LOOK = os.path.join(D, 'LOOK.json'); FWD0 = '2026-12-10'
def freeze_params():
    if os.path.exists(FP): print('already frozen'); return
    rows = Bt.scout_rows(); days = sorted({x['day'] for x in rows}); top = [m for m, _ in __import__('collections').Counter(x['mkt'] for x in rows).most_common(6)]
    tr = [x for x in rows if x['day'] in days[:3]]; Xt, ot, mt, _ = Bt.feats(tr, top); w = Bt.fit(Xt, np.array([x['y'] for x in tr]), ot)
    q = Bt.pr(w, Xt, ot) - mt; s = mt >= 0.75
    P = dict(weights=[float(v) for v in w], top_markets=top, train_settle_days=days[:3], floor=0.75, share=0.25, cut_hi=float(np.percentile(q[s], 75)), cut_lo=float(np.percentile(q[s], 25)), frozen_at=F.now_pt(), forward_from=FWD0, lam=2.0)
    json.dump(P, open(FP, 'w'), indent=1); print(json.dumps(P))
def score():
    P = json.load(open(FP)); w = np.array(P['weights']); rows = [x for x in Bt.scout_rows() if x['legdate'] >= FWD0]
    if not rows: out = dict(ts=F.now_pt(), n=0)
    else:
        Xm, off, mid, _ = Bt.feats(rows, P['top_markets']); q = Bt.pr(w, Xm, off) - mid; s = mid >= P['floor']
        T = [rows[i] for i in np.where(s & (q >= P['cut_hi']))[0]]; Bo = [rows[i] for i in np.where(s & (q <= P['cut_lo']))[0]]
        Bt.Reg.n = 0; out = dict(ts=F.now_pt(), top=Bt.cell(T, 'TOP e'), bottom=Bt.cell(Bo, 'BOTTOM e'), diff=Bt.diff(T, Bo, 'TOP-BOTTOM e'))
        nd = len({x['legdate'] for x in T + Bo}); out['gate_met'] = bool(nd >= 14 and len(T) >= 300 and len(Bo) >= 300)
        if out['gate_met'] and not os.path.exists(LOOK):
            d = out['diff']; out['verdict'] = 'PASS' if d['CI95_game'][0] > 0 else ('KILL' if d['diff_c'] <= 0 else 'INCONCLUSIVE'); json.dump(out, open(LOOK, 'w'), indent=1, default=float)
    open(LOG, 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float)[:1500])
if __name__ == '__main__': {'freeze_params': freeze_params, 'score': score}[sys.argv[1]]()
