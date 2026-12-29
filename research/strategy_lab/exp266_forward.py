#!/usr/bin/env python3
"""Exp 266 forward SHADOW/VETO (IDEA-325; spec exp265_SPEC_batch.md section C, hash exp265_SHA256.txt). PAPER, read-only, no network.
Universe: forward_tracker near-tip legs (exp259_batch.scout_rows: last row per (ticker, side), 0<lead<=3h, settled, 0.03<mid<0.97), sport nba/nhl, market player_{points,rebounds,threes,assists}, leg date >= 2026-12-10, mid >= .75.
Weekly expanding refit: week j = floor((legdate - 2026-12-10)/7). Week 0 model frozen in exp266_forward/week_models.jsonl (ladder only). At score time, for every week j >= 1 whose start is <= today and has no model yet,
fit once on Exp 264 ladder legs + forward legs (this universe, settled now) with legdate < week start; write once; never rewrite. Legs are scored by their own week's model.
Arms: TOP (q >= cut_hi) keep; BOTTOM (q <= cut_lo) veto. LOOK GATE (one look): >= 14 distinct leg dates AND >= 300 legs in each arm. PASS iff TOP-BOTTOM e game CI lower > 0; KILL iff point <= 0; else INCONCLUSIVE (one extension to 28 dates).
  python3 research/strategy_lab/exp266_forward.py score"""
import os, sys, json, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp259_batch as Bt
import exp264_frozen_on_ladder as E64
import exp266_weekly_refit as W6
F = Bt.F; FW = W6.FW; WM = os.path.join(FW, 'week_models.jsonl'); LOG = os.path.join(FW, 'score_log.jsonl'); LOOK = os.path.join(FW, 'LOOK.json'); D0 = datetime.date(2026, 12, 10)
MK = {'player_points', 'player_rebounds', 'player_threes', 'player_assists'}
def wk(d): return (datetime.date.fromisoformat(d) - D0).days // 7
def score():
    models = {j['week']: j for j in (json.loads(l) for l in open(WM) if l.strip())}
    fwd = [x for x in Bt.scout_rows() if x['sport'] in ('nba', 'nhl') and x['mkt'] in MK and x['legdate'] >= str(D0)]
    today = datetime.datetime.now(Bt.F.PT if hasattr(Bt.F, 'PT') else E64.PT).date(); ladder = None
    for j in range(1, (today - D0).days // 7 + 1):
        if j in models: continue
        ws = D0 + datetime.timedelta(days=7 * j)
        if ladder is None: ladder, _ = E64.load(3.0)
        tr = ladder + [x for x in fwd if x['legdate'] < str(ws)]; m = W6.fit_rows(tr); m.update(week=j, week_start=str(ws), n_forward_train=len(tr) - len(ladder), top_markets=W6.TOPM, fitted_at=F.now_pt())
        open(WM, 'a').write(json.dumps(m) + '\n'); models[j] = m
    T, Bo = [], []
    for j in sorted({wk(x['legdate']) for x in fwd}):
        S = [x for x in fwd if wk(x['legdate']) == j]
        if j not in models or not S: continue
        m = models[j]; Xm, off, mid, _ = Bt.feats(S, W6.TOPM); q = Bt.pr(np.array(m['weights']), Xm, off) - mid; s = mid >= 0.75
        T += [S[i] for i in np.where(s & (q >= m['cut_hi']))[0]]; Bo += [S[i] for i in np.where(s & (q <= m['cut_lo']))[0]]
    out = dict(ts=F.now_pt(), n_forward=len(fwd), weeks_modeled=sorted(models))
    if T and Bo:
        Bt.Reg.n = 0; out.update(top=Bt.cell(T, 'TOP e'), bottom=Bt.cell(Bo, 'BOTTOM e'), diff=Bt.diff(T, Bo, 'TOP-BOTTOM e'))
        nd = len({x['legdate'] for x in T + Bo}); out['gate_met'] = bool(nd >= 14 and len(T) >= 300 and len(Bo) >= 300)
        if out['gate_met'] and not os.path.exists(LOOK):
            d = out['diff']; out['verdict'] = 'PASS' if d['CI95_game'][0] > 0 else ('KILL' if d['diff_c'] <= 0 else 'INCONCLUSIVE'); json.dump(out, open(LOOK, 'w'), indent=1, default=float)
    else: out.update(n_top=len(T), n_bottom=len(Bo))
    open(LOG, 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float)[:1500])
if __name__ == '__main__': {'score': score}[sys.argv[1]]()
