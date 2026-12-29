#!/usr/bin/env python3
"""Exp 296 (IDEA-339): lagging neighbor rungs on NBA prop ladders. Spec exp296_SPEC_idea339_lag_neighbors.md (hash exp296_SHA256.txt). PAPER; snapshots.db mode=ro.
  python3 research/strategy_lab/exp296_idea339.py -> exp296_results.json"""
import os, sys, json, datetime, collections, sqlite3, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import numpy as np
from scipy.special import ndtr
import exp278_veto as V
import exp271_idea328 as R
import exp289_v334a as P
M, X, E65, F = V.M, V.X, V.E65, V.F
SER = P.SER; LO, HI, BARRED = P.LO, P.HI, P.BARRED; TH = .04; MOV = .01; GAP = 90
def ts(s): return datetime.datetime.fromisoformat(s).timestamp()
def load():
    c = sqlite3.connect(R.DB, uri=True, timeout=60); S = collections.defaultdict(lambda: collections.defaultdict(dict)); tipof = {}; gdof = {}
    for sr in SER:
        for ke, st, fa, fs, yb, ya, tk, sl in c.execute("select kalshi_event,start_utc,fetched_at,floor_strike,yes_bid,yes_ask,ticker,slot from kalshi_ladder_snapshot where id>3300000 and series=?", (sr,)):
            if fs is None or yb is None or ya is None or not (0 < yb < ya < 1) or not st: continue
            gd, _ = R.evdate(ke)
            if not (LO <= gd <= HI) or gd in BARRED: continue
            S[(ke, tk.rsplit('-', 1)[0], sr)][sl or fa[:16]][tk] = (float(yb), float(ya), float(fs), fa); tipof[ke] = st; gdof[ke] = gd
    return S, tipof, gdof
def fitp(q, sr):
    """LOO fit p_yes for every rung of snapshot q."""
    out = {}
    for tk, (yb, ya, x, _) in q.items():
        oth = [v for k, v in q.items() if k != tk]; f = P.fit([v[2] for v in oth], [(v[0] + v[1]) / 2 for v in oth], 'normal', SER[sr])
        out[tk] = None if f is None else float(1 - ndtr((x - f[0]) / f[1]))
    return out
def loo(q, tk, sr):
    oth = [v for k, v in q.items() if k != tk]; f = P.fit([v[2] for v in oth], [(v[0] + v[1]) / 2 for v in oth], 'normal', SER[sr]); x = q[tk][2]
    return None if f is None else float(1 - ndtr((x - f[0]) / f[1]))
def leg(tk, side, q, ke, gd, sr, kind):
    yb, ya, x, fa = q[tk]; ask = ya if side == 'yes' else 1 - yb
    if not (.05 <= ask <= .95): return None
    return dict(ticker=tk, side=side, ask=round(ask, 4), x=x, mkt=sr, game=ke, legdate=gd, t=fa, kind=kind)
def build(S, tipof, gdof):
    gaps = []; NB = {}; CT = {}; cov = collections.Counter()
    for (ke, pl, sr), slots in S.items():
        tip = ts(tipof[ke]); gd = gdof[ke]; snaps = []
        for sl, q in slots.items():
            q = {t: v for t, v in q.items() if .02 <= (v[0] + v[1]) / 2 <= .98}; fa = max(v[3] for v in q.values()) if q else None
            if fa and len(q) >= 5 and ts(fa) < tip: snaps.append((ts(fa), q))
        snaps.sort(key=lambda z: z[0])
        for i in range(1, len(snaps)):
            t0, q0 = snaps[i - 1]; t1, q1 = snaps[i]; g = (t1 - t0) / 60; gaps.append(g)
            if g > GAP: cov['gap_gt_90'] += 1; continue
            com = [t for t in q1 if t in q0]
            if len(com) < 5: continue
            mid = lambda q, t: (q[t][0] + q[t][1]) / 2
            order = sorted(com, key=lambda t: q1[t][2]); trig = []
            for j, t in enumerate(order):
                if abs(mid(q1, t) - mid(q0, t)) < TH: continue  # speed-up only: every trigger needs |dm| >= TH, so skipping the LOO fits here changes no result
                f0 = {t: loo(q0, t, sr)}; f1 = {t: loo(q1, t, sr)}
                if f0.get(t) is None or f1.get(t) is None: continue
                r0 = mid(q0, t) - f0[t]; r1 = mid(q1, t) - f1[t]; dm = mid(q1, t) - mid(q0, t)
                if r1 >= TH and r0 < TH and dm >= TH: trig.append((j, 'yes', 'UP'))
                elif r1 <= -TH and r0 > -TH and dm <= -TH: trig.append((j, 'no', 'DOWN'))
            unm = {t for t in order if abs(mid(q1, t) - mid(q0, t)) <= MOV}
            if trig:
                cov['trigger_windows'] += 1; cov['triggers'] += len(trig)
                for j, side, d in trig:
                    for k in (j - 1, j + 1):
                        if 0 <= k < len(order) and order[k] in unm:
                            L = leg(order[k], side, q1, ke, gd, sr, d)
                            if L and (L['ticker'], side) not in NB: NB[(L['ticker'], side)] = L
            else:
                for t in unm:
                    for side in ('yes', 'no'):
                        L = leg(t, side, q1, ke, gd, sr, 'CTRL')
                        if L and (t, side) not in CT: CT[(t, side)] = L
    for k in NB: CT.pop(k, None)
    return list(NB.values()), list(CT.values()), gaps, cov
def main():
    S, tipof, gdof = load(); NB, CT, gaps, cov = build(S, tipof, gdof); import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    Ns, un_n = V.settle_legs(NB, res, voids, 'exp296'); Cs, un_c = V.settle_legs(CT, res, voids, 'exp296')
    ga = np.array(gaps) if gaps else np.array([np.nan])
    out = dict(run_at=F.now_pt(), label='IN-SAMPLE NBA prop ladders, game dates Nov 22-Dec 9 excl. Nov 28-29', spec_sha256=open(os.path.join(H, 'exp296_SHA256.txt')).read().split()[0] if os.path.exists(os.path.join(H, 'exp296_SHA256.txt')) else None,
               P0_cadence=dict(n_gaps=len(gaps), median_min=round(float(np.nanmedian(ga)), 2), share_le_15=round(float(np.mean(ga <= 15)), 4), share_le_60=round(float(np.mean(ga <= 60)), 4), adequate=bool(np.nanmedian(ga) <= 60)),
               coverage=dict(cov, ladders=len(S), neighbor_legs=len(NB), control_legs=len(CT), neighbor_settled=len(Ns), neighbor_unsettled=un_n, control_settled=len(Cs), control_unsettled=un_c))
    out['P1_neighbor_e'] = M.mean_cell(Ns)
    strat = lambda x: (x['mkt'], x['side'], min(int(x['ask'] * 10), 9)); cm = collections.defaultdict(list)
    for x in Cs: cm[strat(x)].append(x['e'])
    adj = []; drop = 0
    for x in Ns:
        c = cm.get(strat(x))
        if not c: drop += 1; continue
        adj.append(dict(x, e_adj=x['e'] - float(np.mean(c))))
    out['P2_PRIMARY_neighbor_minus_control'] = dict(M.mean_cell(adj, 'e_adj'), dropped_no_stratum=drop)
    for d in ('UP', 'DOWN'): out[f'P{3 if d == "UP" else 4}_{d}_minus_control'] = M.mean_cell([x for x in adj if x['kind'] == d], 'e_adj')
    out['control_e_all'] = M.mean_cell(Cs); out['by_market_neighbor'] = dict(collections.Counter(x['mkt'] for x in Ns))
    p2 = out['P2_PRIMARY_neighbor_minus_control']; nd = len({x['legdate'] for x in adj})
    out['n_days_P2'] = nd
    if 'CI95_game' not in p2: out['verdict'] = 'TOO FEW'
    else: out['verdict'] = 'LEAD (needs spec curve)' if p2['CI95_game'][0] > 0 and nd >= 10 else ('NOT SUPPORTED' if p2['mean_c'] <= 0 else 'INCONCLUSIVE')
    out['m_cells'] = 4
    json.dump(out, open(os.path.join(H, 'exp296_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, default=float, indent=1))
if __name__ == '__main__': main()
