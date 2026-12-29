#!/usr/bin/env python3
"""Exp 281 (IDEA-334 off-curve rungs). Spec exp281_SPEC_idea334.md (hash exp281_SHA256.txt). PAPER, read-only.
  python3 research/strategy_lab/exp281_idea334.py insample   IN-SAMPLE Dec 1-9 cells -> exp281_results.json
  python3 research/strategy_lab/exp281_idea334.py freeze     events with tip date >= 2026-12-10 whose tip has passed -> exp281_forward/frozen.jsonl (write-once per event; re-extracts recorder)
  python3 research/strategy_lab/exp281_idea334.py score      forward cells + gates (run settle_status prewarm first) -> exp281_forward/score_log.jsonl, LOOK_<mkt>_<side>.json (once each)"""
import os, sys, json, datetime, collections, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr
from scipy.stats import t as tdist
import exp278_veto as V
M, E65, S7, X, F = V.M, V.E65, V.S7, V.X, V.F; PT = V.PT
FW = os.path.join(H, 'exp281_forward'); DD = os.path.join(H, 'exp281_data'); FWD0 = '2026-12-10'; MINO = 5
CDF = dict(normal=lambda z: ndtr(z), t5=lambda z: tdist.cdf(z, 5))
def fit_spread(pts, fam):
    pts = [(t, x, p) for t, x, p in pts if 0.02 <= p <= 0.98]; teams = sorted({t for t, _, _ in pts})
    if len(pts) < MINO or len({x for _, x, _ in pts}) < 2 or not (1 <= len(teams) <= 2): return None
    A = teams[0]; sg = np.array([1.0 if t == A else -1.0 for t, _, _ in pts]); xs = np.array([x for _, x, _ in pts]); ps = np.array([p for _, _, p in pts]); C = CDF[fam]; best = None
    for s0 in (-30, -15, 0, 15, 30):
        try: o = least_squares(lambda th: C((sg * th[0] - xs) / th[1]) - ps, [s0, 11.0], bounds=([-80, 3], [80, 40]))
        except Exception: continue
        if o.success and (best is None or o.cost < best.cost): best = o
    if best is None: return None
    return dict(A=A, teams=teams, loc=float(best.x[0]), sc=float(best.x[1]))
def fit_total(pts, fam):
    pts = [(x, p) for x, p in pts if 0.02 <= p <= 0.98]
    if len(pts) < MINO or len({x for x, _ in pts}) < 2: return None
    xs = np.array([x for x, _ in pts]); ps = np.array([p for _, p in pts]); m0 = float(np.median(xs)); C = CDF[fam]; best = None
    for t0 in (m0 - 10, m0, m0 + 10):
        try: o = least_squares(lambda th: C((th[0] - xs) / th[1]) - ps, [t0, 16.0], bounds=([60, 3], [260, 40]))
        except Exception: continue
        if o.success and (best is None or o.cost < best.cost): best = o
    if best is None: return None
    return dict(T=float(best.x[0]), sc=float(best.x[1]))
def legs_event(code, date, mkt, q, cov):
    """q: {ticker: [yb, ya, x]} -> legs with LOO P for both fits, both sides"""
    L = []
    for tk, (b, a, x) in q.items():
        others = {k: v for k, v in q.items() if k != tk}; py = {}
        for fam in ('normal', 't5'):
            if mkt == 'SPREAD':
                tm = S7.team(tk); f = fit_spread([(S7.team(k), v[2], (v[0] + v[1]) / 2) for k, v in others.items()], fam)
                if f is None or tm not in f['teams']: py[fam] = None; continue
                sg = 1.0 if tm == f['A'] else -1.0; py[fam] = float(CDF[fam]((sg * f['loc'] - x) / f['sc']))
            else:
                f = fit_total([(v[2], (v[0] + v[1]) / 2) for v in others.values()], fam); py[fam] = None if f is None else float(CDF[fam]((f['T'] - x) / f['sc']))
        if py['normal'] is None and py['t5'] is None: cov[f'{mkt}_rung_no_loo_fit'] += 1; continue
        for side in ('yes', 'no'):
            ask, bid = (a, b) if side == 'yes' else (1 - b, 1 - a)
            if not (0 < bid < ask < 1 and 0.03 < (ask + bid) / 2 < 0.97): cov[f'{mkt}_{side}_price_filter'] += 1; continue
            r = {fam: (None if p is None else ask - (p if side == 'yes' else 1 - p)) for fam, p in py.items()}
            L.append(dict(ticker=tk, side=side, mkt=mkt, ask=ask, bid=bid, x=x, resid_normal=r['normal'], resid_t5=r['t5'], game=code, legdate=date))
    return L
def all_legs(ev):
    cov = collections.Counter(); L = []
    for code, e in ev.items():
        for mkt in ('SPREAD', 'TOTAL'):
            if mkt in e: L += legs_event(code, e['date'], mkt, e[mkt]['q'], cov)
    return L, cov
BINS = [('B1_le_-4c', lambda r: r <= -0.04), ('B2_-4_to_-2c', lambda r: -0.04 < r <= -0.02), ('B3_-2_to_0c', lambda r: -0.02 < r <= 0), ('B4_gt_0', lambda r: r > 0)]
def cell(S, fam):
    c = M.mean_cell(S)
    if len(S) >= 3: c['mean_resid_c'] = X.pp(float(np.mean([x['resid_' + fam] for x in S])))
    return c
def cells(L, insample):
    out = {}; m = 0
    for mkt in ('SPREAD', 'TOTAL'):
        for side in ('yes', 'no'):
            for fam in ('normal', 't5'):
                S = [x for x in L if x['mkt'] == mkt and x['side'] == side and x['resid_' + fam] is not None]; k = f'{mkt}_{side}_{fam}'
                for nm, f_ in BINS: out[f'{k}_{nm}'] = cell([x for x in S if f_(x['resid_' + fam])], fam); m += 1
                out[f'{k}_LE_-2c'] = cell([x for x in S if x['resid_' + fam] <= -0.02], fam); m += 1
                if insample: out[f'{k}_V334c_ge_+4c'] = cell([x for x in S if x['resid_' + fam] >= 0.04], fam); m += 1
    out['m_cells'] = m; return out
def load_res():
    import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    return res, voids
def insample():
    fp = os.path.join(DD, 'extract_since_dec1.json')
    ev = json.load(open(fp)) if os.path.exists(fp) else V.extract('2026-12-01')
    ev = {k: v for k, v in ev.items() if '2026-12-01' <= v['date'] <= '2026-12-09'}
    L, cov = all_legs(ev); res, voids = load_res(); Ls, un = V.settle_legs(L, res, voids, 'exp281')
    out = dict(run_at=F.now_pt(), label='IN-SAMPLE Dec 1-9 (9 dates), TOO SHORT', coverage=dict(cov, events=len(ev), legs=len(L), settled=len(Ls), unsettled=un,
               unsettled_by_date=dict(collections.Counter(x['legdate'] for x in L if res.get(x['ticker']) not in ('yes', 'no')))))
    out.update(cells(Ls, True)); json.dump(out, open(os.path.join(H, 'exp281_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
def freeze():
    os.makedirs(FW, exist_ok=True); now = datetime.datetime.now(PT).timestamp(); ev = {k: v for k, v in V.extract(FWD0).items() if v['tip'] < now}
    fp = os.path.join(FW, 'frozen.jsonl'); have = set()
    if os.path.exists(fp): have = {json.loads(l)['code'] for l in open(fp)}
    n = 0
    with open(fp, 'a') as fh:
        for code, e in ev.items():
            if code in have or not ('SPREAD' in e or 'TOTAL' in e): continue
            fh.write(json.dumps(dict(code=code, date=e['date'], tip=e['tip'], SPREAD=e.get('SPREAD'), TOTAL=e.get('TOTAL'), frozen_at=F.now_pt())) + '\n'); n += 1
    log = dict(ts=F.now_pt(), cmd='freeze', new_events=n, total_events=len(have) + n); open(os.path.join(FW, 'freeze_log.jsonl'), 'a').write(json.dumps(log) + '\n'); print(json.dumps(log))
def score():
    os.makedirs(FW, exist_ok=True); fp = os.path.join(FW, 'frozen.jsonl'); today = datetime.datetime.now(PT).strftime('%Y-%m-%d'); out = dict(ts=F.now_pt())
    ev = {}
    if os.path.exists(fp):
        for l in open(fp):
            j = json.loads(l)
            if j['date'] >= today: continue
            ev[j['code']] = {k: j[k] for k in ('date', 'SPREAD', 'TOTAL') if j.get(k)}
    if not ev: out['note'] = 'no frozen events before today yet'
    else:
        L, cov = all_legs(ev); res, voids = load_res(); Ls, un = V.settle_legs(L, res, voids, 'exp281_fwd'); out['coverage'] = dict(cov, events=len(ev), legs=len(L), settled=len(Ls), unsettled=un); out.update(cells(Ls, False)); out['looks'] = {}
        for mkt in ('SPREAD', 'TOTAL'):
            for side in ('yes', 'no'):
                S = [x for x in Ls if x['mkt'] == mkt and x['side'] == side and x['resid_normal'] is not None and x['resid_normal'] <= -0.02]; p = out[f'{mkt}_{side}_normal_LE_-2c']
                nd = len({x['legdate'] for x in S}); g = dict(n_dates=nd, n_legs=len(S), gate_met=bool(nd >= 14 and len(S) >= 150)); lk = os.path.join(FW, f'LOOK_{mkt}_{side}.json')
                if g['gate_met'] and not os.path.exists(lk) and p.get('CI95_game'):
                    g['verdict'] = 'KEEP' if p['CI95_game'][0] > 0 else ('KILL' if p['mean_c'] <= 0 else 'INCONCLUSIVE'); json.dump(dict(gate=g, cell=p, t5_beside=out[f'{mkt}_{side}_t5_LE_-2c'], ts=out['ts']), open(lk, 'w'), indent=1, default=float)
                out['looks'][f'{mkt}_{side}'] = g
    open(os.path.join(FW, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float)[:3000])
if __name__ == '__main__': dict(insample=insample, freeze=freeze, score=score)[sys.argv[1]]()
