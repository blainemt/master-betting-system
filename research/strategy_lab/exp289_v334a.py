#!/usr/bin/env python3
"""Exp 289 (V-334a): IDEA-334 off-curve rungs on NBA prop ladders, LOO normal/t5, in-sample Nov 22-Dec 9. Spec exp289_SPEC_v334a_nba_props.md (hash exp289_SHA256.txt). PAPER; snapshots.db mode=ro.
  python3 research/strategy_lab/exp289_v334a.py insample -> exp289_results.json"""
import os, sys, json, datetime, collections, sqlite3, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr
from scipy.stats import t as tdist
import exp278_veto as V
import exp271_idea328 as R
M, X, E65, F = V.M, V.X, V.E65, V.F
SER = {'KXNBAPTS': 5.0, 'KXNBAREB': 5.0, 'KXNBAAST': 5.0, 'KXNBA3PT': 1.5}; CDF = dict(normal=lambda z: ndtr(z), t5=lambda z: tdist.cdf(z, 5)); LO, HI = '2026-11-22', '2026-12-09'; BARRED = ('2026-11-28', '2026-11-29')
def fit(xs, ps, fam, sd0):
    xs = np.array(xs); ps = np.array(ps); C = CDF[fam]
    if len(xs) < 4 or len(set(xs)) < 3: return None
    best = None
    for m0 in (xs.min(), float(np.median(xs)), xs.max()):
        try: o = least_squares(lambda th: 1 - C((xs - th[0]) / th[1]) - ps, [m0, sd0], bounds=([-5, 0.3], [90, 25]))
        except Exception: continue
        if o.success and (best is None or o.cost < best.cost): best = o
    return None if best is None else (float(best.x[0]), float(best.x[1]))
def ladders():
    c = sqlite3.connect(R.DB, uri=True, timeout=60); S = collections.defaultdict(lambda: collections.defaultdict(dict)); tipof = {}; gdof = {}
    for sr in SER:
        for ke, st, fa, fs, yb, ya, tk, sl in c.execute("select kalshi_event,start_utc,fetched_at,floor_strike,yes_bid,yes_ask,ticker,slot from kalshi_ladder_snapshot where id>3300000 and series=?", (sr,)):
            if fs is None or yb is None or ya is None or not (0 < yb < ya < 1) or not st: continue
            gd, _ = R.evdate(ke)
            if not (LO <= gd <= HI) or gd in BARRED: continue
            S[(ke, tk.rsplit('-', 1)[0], sr)][sl or fa[:16]][tk] = (float(yb), float(ya), float(fs), fa); tipof[ke] = st; gdof[ke] = gd
    out = {}
    for key, slots in S.items():
        tst = datetime.datetime.fromisoformat(tipof[key[0]]).timestamp(); best = None
        for sl, q in slots.items():
            fa = max(v[3] for v in q.values()); lead = (tst - datetime.datetime.fromisoformat(fa).timestamp()) / 3600
            if 0 < lead <= 3 and (best is None or fa > best[0]):
                g = {t: v for t, v in q.items() if .02 <= (v[0] + v[1]) / 2 <= .98}
                if len(g) >= 5: best = (fa, g)
        if best: out[key] = (best[1], gdof[key[0]])
    return out
def legs(L):
    out = []; cov = collections.Counter()
    for (ke, pl, sr), (q, gd) in L.items():
        for tk, (yb, ya, x, _) in q.items():
            oth = [v for k, v in q.items() if k != tk]; py = {}
            for fam in ('normal', 't5'):
                f = fit([v[2] for v in oth], [(v[0] + v[1]) / 2 for v in oth], fam, SER[sr]); py[fam] = None if f is None else float(1 - CDF[fam]((x - f[0]) / f[1]))
            if py['normal'] is None and py['t5'] is None: cov['rung_no_loo_fit'] += 1; continue
            for side, ask, bid in (('yes', ya, yb), ('no', 1 - yb, 1 - ya)):
                if not (0 < bid < ask < 1 and .03 < (ask + bid) / 2 < .97): cov['price_filter'] += 1; continue
                r = {fm: (None if p is None else ask - (p if side == 'yes' else 1 - p)) for fm, p in py.items()}
                out.append(dict(ticker=tk, side=side, ask=ask, bid=bid, x=x, mkt=sr, resid_normal=r['normal'], resid_t5=r['t5'], game=ke, legdate=gd))
    return out, cov
BINS = [('B1_le_-4c', lambda r: r <= -.04), ('B2_-4_to_-2c', lambda r: -.04 < r <= -.02), ('B3_-2_to_0c', lambda r: -.02 < r <= 0), ('B4_gt_0', lambda r: r > 0), ('LE_-2c', lambda r: r <= -.02), ('V334c_ge_+4c', lambda r: r >= .04)]
def main():
    L = ladders(); Lg, cov = legs(L); import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    Ls, un = V.settle_legs(Lg, res, voids, 'exp289'); out = dict(run_at=F.now_pt(), label='IN-SAMPLE game dates Nov 22-Dec 9 excl. Nov 28-29 (barred, not shown), per-cell TOO SHORT if n_days<14', coverage=dict(cov, ladders=len(L), by_market=dict(collections.Counter(k[2] for k in L)), legs=len(Lg), settled=len(Ls), unsettled=un)); m = 0
    for side in ('yes', 'no'):
        for fam in ('normal', 't5'):
            S = [x for x in Ls if x['side'] == side and x['resid_' + fam] is not None]
            for nm, f_ in BINS:
                T = [x for x in S if f_(x['resid_' + fam])]; c = M.mean_cell(T); m += 1
                if len(T) >= 3: c['mean_resid_c'] = X.pp(float(np.mean([x['resid_' + fam] for x in T]))); c['by_market'] = dict(collections.Counter(x['mkt'] for x in T))
                out[f'{side}_{fam}_{nm}'] = c
    out['m_cells'] = m; json.dump(out, open(os.path.join(H, 'exp289_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, default=float)[:300])
if __name__ == '__main__': main()
