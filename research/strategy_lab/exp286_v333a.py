#!/usr/bin/env python3
"""Exp 286 (V-333a): model-vs-ladder-fit gap veto on NBA player props, in-sample Dec 3-9. Spec exp286_SPEC_v333a_nba_props_gap.md (hash exp286_SHA256.txt). PAPER; snapshots.db mode=ro.
  python3 research/strategy_lab/exp286_v333a.py insample -> exp286_results.json"""
import os, sys, json, math, datetime, collections, sqlite3, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr
import exp278_veto as V
import exp271_idea328 as R
M, X, E65, F = V.M, V.X, V.E65, V.F; ROOT = E65.ROOT; PT = E65.PT; GAP = 0.03
SER = {'player_points': 'KXNBAPTS', 'player_rebounds': 'KXNBAREB', 'player_assists': 'KXNBAAST', 'player_threes': 'KXNBA3PT'}
def tracker():
    res = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): res[r['ticker']] = r['result']
    last = {}; cov = collections.Counter()
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        if '"nba"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'nba' or r.get('market') not in SER or not r.get('tip') or not r.get('logged_at'): continue
        a, b = r.get('ask'), r.get('bid')
        if a is None or b is None or a <= b or not (0.70 <= a <= 0.97) or not (0.03 < (a + b) / 2 < 0.97) or r.get('model_p') is None: continue
        lead = (X.ep(r['tip'].replace('Z', '+00:00')) - X.ep(r['logged_at'].replace('Z', '+00:00'))) / 3600
        if lead <= 0 or lead > 3: continue
        d = datetime.datetime.fromisoformat(r['tip'].replace('Z', '+00:00')).astimezone(PT).strftime('%Y-%m-%d')
        if not ('2026-12-03' <= d <= '2026-12-09'): cov['out_of_window'] += 1; continue
        k = (r['ticker'], r['side'].lower())
        if k not in last or lead < last[k]['lead']: last[k] = dict(ticker=r['ticker'], side=r['side'].lower(), lead=lead, ask=float(a), bid=float(b), model_p=float(r['model_p']), cal_p=None if r.get('cal_p') is None else float(r['cal_p']), mkt=r['market'], event=r['event'], player=r['ticker'].rsplit('-', 1)[0], game=r['event'], legdate=d, tip=X.ep(r['tip'].replace('Z', '+00:00')))
    return list(last.values()), res, cov
def ladders(events):
    c = sqlite3.connect(R.DB, uri=True, timeout=60); S = collections.defaultdict(lambda: collections.defaultdict(dict)); tipof = {}
    for sr in SER.values():
        for ke, st, fa, fs, yb, ya, tk, sl in c.execute("select kalshi_event,start_utc,fetched_at,floor_strike,yes_bid,yes_ask,ticker,slot from kalshi_ladder_snapshot where id>3300000 and series=?", (sr,)):
            if ke not in events or fs is None or yb is None or ya is None or not (0 < yb < ya < 1) or not st: continue
            S[(ke, tk.rsplit('-', 1)[0])][sl or fa[:16]][tk] = (float(yb), float(ya), float(fs), fa); tipof[ke] = st
    out = {}
    for key, slots in S.items():
        tst = datetime.datetime.fromisoformat(tipof[key[0]]).timestamp(); best = None
        for sl, q in slots.items():
            fa = max(v[3] for v in q.values()); lead = (tst - datetime.datetime.fromisoformat(fa).timestamp()) / 3600
            if 0 < lead <= 3 and (best is None or fa > best[0]):
                good = {t: v for t, v in q.items() if .02 <= (v[0] + v[1]) / 2 <= .98}
                if len(good) >= 4: best = (fa, good)
        if best: out[key] = best[1]
    return out
def fit(q, sd0):
    xs = np.array([v[2] for v in q.values()]); ps = np.array([(v[0] + v[1]) / 2 for v in q.values()]); bestf = None
    if len(set(xs)) < 3: return None
    for m0 in (xs.min(), float(np.median(xs)), xs.max()):
        try: o = least_squares(lambda th: 1 - ndtr((xs - th[0]) / th[1]) - ps, [m0, sd0], bounds=([-5, 0.3], [90, 25]))
        except Exception: continue
        if o.success and (bestf is None or o.cost < bestf.cost): bestf = o
    if bestf is None: return None
    return dict(mu=float(bestf.x[0]), sd=float(bestf.x[1]), rmse=float(np.sqrt(np.mean(bestf.fun ** 2))), n=len(xs))
def run():
    rows, trk, cov0 = tracker(); events = {r['event'] for r in rows}; L = ladders(events); cov = collections.Counter(cov0); fits = {}; out_rows = []
    xmap = {}
    for key, q in L.items():
        sd0 = 1.5 if 'KXNBA3PT' in key[0] else 5.0; f = fit(q, sd0)
        if f: fits[key] = f; xmap[key] = {tk: v[2] for tk, v in q.items()}
    for r in rows:
        key = (r['event'], r['player']); f = fits.get(key)
        if not f or r['ticker'] not in xmap[key]: cov['no_ladder_fit_' + r['mkt']] += 1; continue
        x = xmap[key][r['ticker']]; p = float(1 - ndtr((x - f['mu']) / f['sd'])); pl = p if r['side'] == 'yes' else 1 - p
        out_rows.append(dict(r, p_ladder=pl, gap=r['model_p'] - pl, gap_cal=None if r['cal_p'] is None else r['cal_p'] - pl, g305=r['model_p'] - r['ask'], fit_rmse=f['rmse'], mid_wedge=pl - (r['ask'] + r['bid']) / 2)); cov['ok_' + r['mkt']] += 1
    import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    Lset, un = V.settle_tracker(out_rows, trk, res, voids, 'exp286'); cov['rows'] = len(rows); cov['with_fit'] = len(out_rows); cov['settled'] = len(Lset); cov['unsettled'] = un
    return Lset, dict(cov), fits
def main():
    Lset, cov, fits = run(); out = dict(run_at=F.now_pt(), label='IN-SAMPLE Dec 3-9 (NBA tracker rows begin Dec 3), TOO SHORT', coverage=cov, n_ladder_fits=len(fits), mean_fit_rmse=round(float(np.mean([f['rmse'] for f in fits.values()])), 4))
    out['probs'] = 'S1 model_p = nba-p0-cv-selected raw (primary); S2 cal_p = alt_ladder_v1.leg_prob (ladder-derived name, not independent); P_ladder normal fit on ladder mids incl. the rung (no LOO)'
    for sd in ('yes', 'no'):
        S = [x for x in Lset if x['side'] == sd]; o = dict(n=len(S), games=len({x['game'] for x in S}), hit=round(float(np.mean([x['y'] for x in S])), 4), model_p=round(float(np.mean([x['model_p'] for x in S])), 4), P_ladder=round(float(np.mean([x['p_ladder'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4), mean_mid_wedge_pp=round(100 * float(np.mean([x['mid_wedge'] for x in S])), 2))
        o.update(V.bin_cells(S, 'gap', 'model_p', 'S1_model_p')); Sc = [x for x in S if x['gap_cal'] is not None]; o.update(V.bin_cells(Sc, 'gap_cal', 'cal_p', 'S2_cal_p'))
        K = [x for x in S if x['g305'] < GAP]; Vt = [x for x in S if x['g305'] >= GAP]; o['IDEA305_KEPT_minus_VETOED'] = dict(M.diff_cell(K, Vt), n_kept=len(K), n_vetoed=len(Vt)); o['overlap'] = V.overlap(S, f'NBA props {sd}: gap flag vs 305 flag')
        o['by_market_desc'] = {mk: dict(n=len([x for x in S if x['mkt'] == mk]), hit=round(float(np.mean([x['y'] for x in S if x['mkt'] == mk])), 4), model_p=round(float(np.mean([x['model_p'] for x in S if x['mkt'] == mk])), 4), P_ladder=round(float(np.mean([x['p_ladder'] for x in S if x['mkt'] == mk])), 4), ask=round(float(np.mean([x['ask'] for x in S if x['mkt'] == mk])), 4), gap_pp=round(100 * float(np.mean([x['gap'] for x in S if x['mkt'] == mk])), 2)) for mk in SER if any(x['mkt'] == mk for x in S)}
        out[sd] = o
    out['m_cells'] = 22; json.dump(out, open(os.path.join(H, 'exp286_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, default=float)[:400])
if __name__ == '__main__': main()
