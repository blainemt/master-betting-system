#!/usr/bin/env python3
"""Exp 300: V-344a/b/c. Spec exp300_SPEC.md (hash exp300_SHA256.txt). PAPER, read-only, descriptive, 0 cells."""
import os, sys, json, sqlite3, collections, datetime as dt, bisect, time
from statistics import NormalDist
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exp298_lib as Lb
import settle_status as SS
import exp239_nba_threes_tails as A9
H = Lb.H; ep = Lb.ep; fee = Lb.fee; ND = NormalDist()
res, voids = SS.load_known(); r2, _ = A9.load_results()
for k, v in r2.items(): res.setdefault(k, v)
BAR = (dt.date(2026, 11, 28), dt.date(2026, 11, 29))
SER = {'nhl': ('KXNHLPTS', 'KXNHLGOAL', 'KXNHLTOTAL', 'KXNHLSPREAD'), 'nfl': ('KXNFLREC', 'KXNFLRECYDS', 'KXNFLRSHYDS', 'KXNFLPASSYDS')}
cache = os.path.join(H, 'exp298_data', 'exp300_snap.json')
if not os.path.exists(cache):
    c = sqlite3.connect('file:' + os.path.join(Lb.ROOT, 'data', 'snapshots.db') + '?mode=ro', uri=True); allser = {s for v in SER.values() for s in v}
    out = collections.defaultdict(list); lo = 0
    while lo < 6600000:
        for tk, se, fa, su, yb, ya, nb, na in c.execute("select ticker,series,fetched_at,start_utc,yes_bid,yes_ask,no_bid,no_ask from kalshi_ladder_snapshot where id>? and id<=?", (lo, lo + 250000)):
            if se in allser: out[tk].append((fa, su, yb, ya, nb, na))
        lo += 250000
    json.dump(out, open(cache, 'w'))
SN = json.load(open(cache))
WIN = (('0.25-3h', 0.25, 3), ('3-8h', 3, 8), ('8-18h', 8, 18), ('18-36h', 18, 36))
def side_q(r, side):
    fa, su, yb, ya, nb, na = r
    if side == 'yes': a, b = ya, yb
    else: a = na if na is not None else (1 - yb if yb is not None else None); b = nb if nb is not None else (1 - ya if ya is not None else None)
    return a, b
def boot(v, g, B=2000, seed=344):
    d = collections.defaultdict(list)
    for x, k in zip(v, g): d[k].append(x)
    G = list(d.values()); s = np.array([sum(x) for x in G]); n = np.array([len(x) for x in G]); k = np.random.default_rng(seed).integers(0, len(G), (B, len(G))); m = s[k].sum(1) / n[k].sum(1)
    return [round(float(q), 2) for q in np.percentile(m, [2.5, 97.5])]
def stat(x, f):
    if not x: return dict(n=0)
    v = [f(r) for r in x]; days = sorted({r['gd'] for r in x})
    return dict(n=len(x), n_games=len({r['game'] for r in x}), mean=round(float(np.mean(v)), 2), ci=boot(v, [r['game'] for r in x]), date_min=str(days[0]), date_max=str(days[-1]), n_days=len(days), TOO_SHORT=len(days) < 14)
def build(league, thursday=False):
    rows = []
    for tk, rs in SN.items():
        if tk.split('-')[0] not in SER[league]: continue
        su = [r[1] for r in rs if r[1]]
        if not su: continue
        tip = ep(collections.Counter(su).most_common(1)[0][0]); gd = Lb.tdate(tk)
        if gd is None: continue
        if thursday and dt.datetime.fromtimestamp(tip, Lb.PT).weekday() != 3: continue
        rr = res.get(tk)
        if rr not in ('yes', 'no'): continue
        for side in ('yes', 'no'):
            q = []
            for r in rs:
                a, b = side_q(r, side)
                if a is None or not (0 < a <= 1): continue
                q.append(((tip - ep(r[0])) / 3600, a, b))
            for nm, lo, hi in WIN:
                z = [x for x in q if lo < x[0] <= hi]
                if not z: continue
                l, a, b = min(z, key=lambda x: x[0])
                rows.append(dict(tk=tk, side=side, win=nm, lead=l, a=a, b=b, y=1.0 if rr == side else 0.0, game=Lb.event_of(tk), gd=gd, barred=gd in BAR, series=tk.split('-')[0]))
    return rows
def report(rows, label):
    NB = [r for r in rows if not r['barred']]; out = {}
    for nm, _, _ in WIN:
        x = [r for r in NB if r['win'] == nm and r['a'] >= 0.80]
        o = dict(hit_minus_ask_pp=stat(x, lambda r: (r['y'] - r['a']) * 100), mean_ask=round(float(np.mean([r['a'] for r in x])), 4) if x else None, hit=round(float(np.mean([r['y'] for r in x])), 4) if x else None)
        xb = [r for r in x if r['b'] is not None]
        o['mean_spread_c'] = round(float(np.mean([(r['a'] - r['b']) * 100 for r in xb])), 2) if xb else None
        o['hit_minus_mid_pp'] = stat(xb, lambda r: (r['y'] - (r['a'] + r['b']) / 2) * 100)
        out[nm] = o
    # paired W1 vs W3
    by = collections.defaultdict(dict)
    for r in NB: by[(r['tk'], r['side'])][r['win']] = r
    P = [(d['3-8h'], d['18-36h']) for d in by.values() if '3-8h' in d and '18-36h' in d and d['3-8h']['a'] >= 0.80]
    pr = [dict(game=a['game'], gd=a['gd'], dask=(b['a'] - a['a']) * 100, dmid=(((b['a'] + b['b']) / 2) - ((a['a'] + a['b']) / 2)) * 100 if None not in (a['b'], b['b']) else None, y=a['y']) for a, b in P]
    out['paired_W1ask>=0.80_with_W3'] = dict(n=len(pr), W3_ask_minus_W1_ask_c=stat(pr, lambda r: r['dask']), W3_mid_minus_W1_mid_c=stat([r for r in pr if r['dmid'] is not None], lambda r: r['dmid']), hit=round(float(np.mean([r['y'] for r in pr])), 4) if pr else None)
    out['barred_shown_only_n_rows'] = sum(1 for r in rows if r['barred'])
    out['n_ticker_side_window_rows'] = len(rows)
    return out
OUT = {}
nh = build('nhl'); OUT['V344a_NHL_all'] = report(nh, 'nhl')
OUT['V344a_NHL_PTS_only'] = report([r for r in nh if r['series'] == 'KXNHLPTS'], 'nhl_pts'); OUT['V344a_NHL_GOAL_only'] = report([r for r in nh if r['series'] == 'KXNHLGOAL'], 'nhl_goal')
nf = build('nfl', thursday=True); OUT['V344b_NFL_Thursday_props'] = report(nf, 'nfl_thu')
# V-344c CBB totals from tracker
TRK = collections.defaultdict(list)
for l in open(os.path.join(Lb.ROOT, 'research', 'forward_tracker', 'log.jsonl')):
    if '"ncaab"' not in l or '"total"' not in l: continue
    try: x = json.loads(l)
    except Exception: continue
    if x.get('sport') != 'ncaab' or x.get('market') != 'total' or x.get('threshold') is None or not x.get('tip') or x.get('ask') is None or x.get('bid') is None: continue
    TRK[(x['ticker'], x['side'])].append((ep(x['tip']) - ep(x['logged_at']), x['ask'], x['bid'], x['event'], float(x['threshold']), x.get('team')))
SD = 16.53; W3 = {}
for k, v in TRK.items():
    z = [r for r in v if 18 < r[0] / 3600 <= 36] if False else [r for r in v if 18 * 3600 < r[0] <= 36 * 3600]
    if z: W3[k] = min(z, key=lambda r: r[0])
rung = collections.defaultdict(dict)
for (tk, side), r in W3.items():
    if r[5] != 'over' or r[1] <= r[2]: continue
    mid = (r[1] + r[2]) / 2; p = mid if side == 'yes' else 1 - mid; rung[r[3]].setdefault(tk, []).append((p, r[4]))
rung = {e: {t: (np.mean([x[0] for x in v]), v[0][1]) for t, v in d.items()} for e, d in rung.items()}
legs = []
for (tk, side), r in W3.items():
    if r[5] != 'over': continue
    e = r[3]; oth = [(p, th) for t, (p, th) in rung.get(e, {}).items() if t != tk and 0.03 <= p <= 0.97]
    if len(oth) < 2: continue
    w = np.array([p * (1 - p) for p, _ in oth]); m = float(np.sum(w * np.array([th + SD * ND.inv_cdf(p) for p, th in oth])) / w.sum())
    pov = 1 - ND.cdf((r[4] - m) / SD); anc = pov if side == 'yes' else 1 - pov
    rr = res.get(tk)
    if anc < 0.80 or rr not in ('yes', 'no'): continue
    later = sorted([x for x in TRK[(tk, side)] if x[0] / 3600 >= 0.25 and x[0] < r[0]], key=lambda x: -x[0])   # chronological (largest lead first)
    w1 = [x for x in TRK[(tk, side)] if 3 < x[0] / 3600 <= 8]; w1 = min(w1, key=lambda x: x[0]) if w1 else None
    gd = Lb.tdate(tk); legs.append(dict(tk=tk, side=side, anc=anc, a0=r[1], later=later, w1a=w1[1] if w1 else None, y=1.0 if rr == side else 0.0, game=Lb.event_of(tk), gd=gd, barred=gd in BAR))
LNB = [l for l in legs if not l['barred']]
def sim(d):
    R = []
    for l in LNB:
        b = round(l['anc'] - d, 2); fill = next((x for x in l['later'] if x[1] <= b + 1e-9), None)
        R.append(dict(l, bid=b, filled=fill is not None, fill_lead=(fill[0] / 3600 if fill else None)))
    F = [r for r in R if r['filled']]; U = [r for r in R if not r['filled'] and r['w1a'] is not None]
    return dict(delta=d, n_legs=len(R), fill_rate=round(len(F) / len(R), 4) if R else None, median_fill_lead_h=round(float(np.median([r['fill_lead'] for r in F])), 1) if F else None,
                e_at_W3_ask_all_legs_c=stat(R, lambda r: (r['y'] - r['a0'] - fee(r['a0'])) * 100), e_filled_at_bid_c=stat(F, lambda r: (r['y'] - r['bid'] - fee(r['bid'])) * 100),
                e_filled_if_bought_at_W3_ask_c=stat(F, lambda r: (r['y'] - r['a0'] - fee(r['a0'])) * 100), unfilled_e_at_W1_ask_c=stat(U, lambda r: (r['y'] - r['w1a'] - fee(r['w1a'])) * 100), mean_bid_vs_W3_ask_c=round(float(np.mean([(r['bid'] - r['a0']) * 100 for r in R])), 2) if R else None)
OUT['V344c_CBB_totals_anchor_bid'] = dict(n_anchored_legs_W3_nonbarred=len(LNB), barred_n=len(legs) - len(LNB), sims={f'anchor-{int(d*100)}c': sim(d) for d in (0.01, 0.02, 0.03)})
json.dump(OUT, open(os.path.join(H, 'exp300_results.json'), 'w'), indent=1, default=str)
print(json.dumps(OUT, default=str)[:200])
