#!/usr/bin/env python3
"""Exp 285 (V-332b): NO at ask .85-.95 on NBA / NHL spread ladders. Spec exp285_SPEC_v332b_nba_nhl_spread.md (hash exp285_SHA256.txt). PAPER; snapshots.db mode=ro.
  python3 research/strategy_lab/exp285_v332b.py insample   (game dates Nov 22-Dec 9)
  python3 research/strategy_lab/exp285_v332b.py forward    (incremental ro scan, game dates >= Dec 10 over; score; one look per sport at 14 dates & 150 games)"""
import os, sys, json, re, sqlite3, datetime, collections, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr
import exp271_idea328 as R
import exp276_v324c as M
X, E65, F = R.X, R.E65, M.F; FW = os.path.join(H, 'exp285_forward')
SER = dict(NBA='KXNBASPREAD', NHL='KXNHLSPREAD'); BND = dict(NBA=([-40, 3], [40, 40], (-20, -8, 0, 8, 20), 11.0), NHL=([-5, 0.5], [5, 6], (-1.5, -0.5, 0, 0.5, 1.5), 2.0)); BAND = (.85, .95)
def team(tk): m = re.match(r'([A-Z]+)', tk.split('-')[-1]); return m.group(1) if m else None
def fit(sp, pts):
    pts = [(t, x, p) for t, x, p in pts if .02 <= p <= .98]; teams = sorted({t for t, _, _ in pts})
    if len(pts) < 3 or len({x for _, x, _ in pts}) < 2 or not (1 <= len(teams) <= 2): return None
    lo, hi, st, sc0 = BND[sp]; A = teams[0]; isA = np.array([t == A for t, _, _ in pts]); xs = np.array([x for _, x, _ in pts]); ps = np.array([p for _, _, p in pts]); best = None
    pr = lambda th: np.where(isA, 1 - ndtr((xs - th[0]) / th[1]), ndtr((-xs - th[0]) / th[1]))
    for s0 in st:
        try: o = least_squares(lambda th: pr(th) - ps, [s0, sc0], bounds=(lo, hi))
        except Exception: continue
        if o.success and (best is None or o.cost < best.cost): best = o
    if best is None: return None
    loc, sc = float(best.x[0]), float(best.x[1])
    if len(teams) < 2: return None
    return dict(A=A, loc=loc, sc=sc, S=abs(loc), fav=A if loc > 0 else teams[1], rmse=float(np.sqrt(np.mean(best.fun ** 2))))
def scan(sp, lo, hi, last_id, St):
    c = sqlite3.connect(R.DB, uri=True, timeout=60); mx = last_id; startof = {}
    for i, ke, st, fa, yb, ya, tk, sl in c.execute("select id,kalshi_event,start_utc,fetched_at,yes_bid,yes_ask,ticker,slot from kalshi_ladder_snapshot where id>? and series=?", (last_id, SER[sp])):
        mx = max(mx, i)
        if not ke: continue
        gd, code = R.evdate(ke)
        if not (lo <= gd <= hi): continue
        e = St.setdefault(ke, dict(gd=gd, code=code, start=None, slots={}))
        if st and (e['start'] is None or len(st) >= len(e['start'])): e['start'] = st
        if yb is None or ya is None or not (0 < yb < ya < 1): continue
        e['slots'].setdefault(sl or fa[:16], dict(fa=fa, q={}))['q'][tk] = [float(yb), float(ya), fa]
    return mx
def post(e):
    if not e['start']: return None
    tst = datetime.datetime.fromisoformat(e['start']).timestamp(); best = None
    for sl, v in e['slots'].items():
        fa = max(q[2] for q in v['q'].values()); lead = (tst - datetime.datetime.fromisoformat(fa).timestamp()) / 3600
        if 0 < lead <= 3 and len(v['q']) >= 3 and (best is None or fa > best[0]): best = (fa, {tk: q[:2] + [None] for tk, q in v['q'].items()}, lead)
    return best
def rungx(sp, tk):
    return None
class Reg: n = 0
def legs_for(sp, St, cov, lo, hi, ex=()):
    L = []
    for ke, e in St.items():
        if not (lo <= e['gd'] <= hi): continue
        if e['gd'] in ex: continue
        b = post(e)
        if b is None: cov['no_start_or_no_post_run'] += 1; continue
        q = b[1]; fl = {}
        # floor strike: parse from ticker threshold is not stored; take from rows below
        L.append((ke, e, q))
    return L
def build(sp, St, lo, hi, ex, cov, strikes):
    out = []
    for ke, e, q in legs_for(sp, St, cov, lo, hi, ex):
        pts = []
        for tk, (yb, ya, _) in q.items():
            x = strikes.get(tk)
            if x is None: cov['no_strike'] += 1; continue
            pts.append((team(tk), x, (yb + ya) / 2))
        f = fit(sp, pts)
        if f is None: cov['fit_failed_event'] += 1; continue
        for tk, (yb, ya, _) in q.items():
            x = strikes.get(tk)
            if x is None: continue
            t = team(tk); role = 'fav' if t == f['fav'] else 'dog'; m = f['S'] if role == 'fav' else -f['S']; dist = x - m
            for side, ask, bid in (('no', 1 - yb, 1 - ya), ('yes', ya, yb)):
                if not (0 < bid < ask < 1 and BAND[0] - 1e-9 <= ask <= BAND[1] + 1e-9 and .03 < (ask + bid) / 2 < .97): continue
                out.append(dict(ticker=tk, side=side, ask=ask, bid=bid, x=x, role=role, dist=dist, near=dist < 1.25 * f['sc'], S=f['S'], sc=f['sc'], game=ke, legdate=e['gd']))
        cov['events_fit'] += 1
    return out
def strikes_of(sp, lo_id):
    c = sqlite3.connect(R.DB, uri=True, timeout=60); d = {}
    for tk, fs in c.execute("select distinct ticker,floor_strike from kalshi_ladder_snapshot where id>? and series=? and floor_strike is not null", (lo_id, SER[sp])): d[tk] = float(fs)
    return d
def cells(sp, L, res, voids, tag):
    import settle_status as SS
    need = sorted({x['ticker'] for x in L if x['ticker'] not in res and x['ticker'] not in voids})
    if need: SS.settle_status(need, res=res, voids=voids, label='exp285')
    S = []; un = 0
    for x in L:
        r = res.get(x['ticker'])
        if r not in ('yes', 'no'): un += 1; continue
        y = 1.0 if r == x['side'] else 0.0; S.append(dict(x, y=y, e=X.e_leg(y, x['ask'])))
    NO = [x for x in S if x['side'] == 'no']; YES = [x for x in S if x['side'] == 'yes']; f = lambda c: [x for x in NO if c(x)]; out = dict(sport=sp, unsettled=un, settled_legs=len(S))
    out['C1_PRIMARY_NO'] = M.mean_cell(NO); out['C2_fav'] = M.mean_cell(f(lambda x: x['role'] == 'fav')); out['C3_dog'] = M.mean_cell(f(lambda x: x['role'] == 'dog')); out['C4_near'] = M.mean_cell(f(lambda x: x['near'])); out['C5_far'] = M.mean_cell(f(lambda x: not x['near']))
    for r_ in ('fav', 'dog'):
        for nm, nr in (('near', True), ('far', False)): out[f'C_{r_}_{nm}'] = M.mean_cell(f(lambda x: x['role'] == r_ and x['near'] == nr))
    out['C10_YES_control'] = M.mean_cell(YES); out['desc_ask_.85-.90'] = M.mean_cell(f(lambda x: x['ask'] < .90)); out['desc_ask_.90-.95'] = M.mean_cell(f(lambda x: x['ask'] >= .90))
    if sp == 'NHL': out['desc_strike_1.5'] = M.mean_cell(f(lambda x: x['x'] == 1.5)); out['desc_strike_ge2.5'] = M.mean_cell(f(lambda x: x['x'] >= 2.5))
    out['mean_S_fit'] = round(float(np.mean([x['S'] for x in NO])), 2) if NO else None; out['mean_dist_no'] = round(float(np.mean([x['dist'] for x in NO])), 2) if NO else None; out['cells'] = 10
    return out, NO
def rk():
    import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    return res, voids
def insample():
    res, voids = rk(); out = dict(run_at=F.now_pt(), label='IN-SAMPLE game dates Nov 22-Dec 9 (Nov 28-29 excluded, shown separately), V-332b')
    for sp in ('NBA', 'NHL'):
        St = {}; scan(sp, '2026-11-22', '2026-12-09', 3300000, St); stk = strikes_of(sp, 3300000); cov = collections.Counter()
        L = build(sp, St, '2026-11-22', '2026-12-09', ('2026-11-28', '2026-11-29'), cov, stk); o, NO = cells(sp, L, res, voids, 'in'); o['coverage'] = dict(cov, events_scanned=len(St)); out[sp] = o
        L2 = build(sp, St, '2026-11-28', '2026-11-29', (), collections.Counter(), stk); o2, _ = cells(sp, L2, res, voids, 'barred'); out[sp + '_barred_Nov28_29_C1_only'] = o2['C1_PRIMARY_NO']
        dd = collections.defaultdict(list)
        for x in NO: dd[x['legdate']].append(x['e'])
        out[sp]['C1_by_date_desc'] = {d: dict(n=len(v), e_c=round(100 * sum(v) / len(v), 2)) for d, v in sorted(dd.items())}
    json.dump(out, open(os.path.join(H, 'exp285_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, default=float)[:200])
def forward():
    os.makedirs(FW, exist_ok=True); sf = os.path.join(FW, 'ladders.json'); S = json.load(open(sf)) if os.path.exists(sf) else dict(last_id=6200000, NBA={}, NHL={}); res, voids = rk(); today = str(R.now().astimezone(R.ET).date()); out = dict(ts=R.now().isoformat(timespec='seconds'))
    for sp in ('NBA', 'NHL'):
        S['last_id_' + sp] = scan(sp, '2026-12-10', '9999', S.get('last_id_' + sp, S['last_id']), S[sp]); stk = strikes_of(sp, 6200000); cov = collections.Counter()
        L = build(sp, S[sp], '2026-12-10', str(datetime.date.fromisoformat(today) - datetime.timedelta(days=1)), (), cov, stk); o, NO = cells(sp, L, res, voids, 'fwd'); o['coverage'] = dict(cov)
        nd = len({x['legdate'] for x in NO}); ng = len({x['game'] for x in NO}); o['gate'] = dict(n_dates=nd, n_games=ng, gate_met=bool(nd >= 14 and ng >= 150)); p = o['C1_PRIMARY_NO']; lf = os.path.join(FW, f'LOOK_{sp}.json')
        if o['gate']['gate_met'] and not os.path.exists(lf) and p.get('CI95_game'): o['verdict'] = 'CONFIRM VETO' if p['CI95_game'][1] < 0 else ('DROP' if p['mean_c'] >= 0 else 'CONTINUE'); json.dump(o, open(lf, 'w'), indent=1, default=float)
        out[sp] = o
    json.dump(S, open(sf, 'w')); open(os.path.join(FW, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float)[:1500])
if __name__ == '__main__': dict(insample=insample, forward=forward)[sys.argv[1]]()
