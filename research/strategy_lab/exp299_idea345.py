#!/usr/bin/env python3
"""Exp 299 (IDEA-345). Spec exp299_SPEC.md (hash exp299_SHA256.txt). PAPER, retro, read-only."""
import os, sys, json, re, collections, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exp298_lib as Lb
H = Lb.H; ep = Lb.ep
S = json.load(open(os.path.join(H, 'exp298_data', 'quotes_snap.json'))); TR = json.load(open(os.path.join(H, 'exp298_data', 'quotes_trk.json')))
import collections as C
tipmap = {}
for t, rs in S.items():
    v = [r[1] for r in rs if r[1]]
    if v: tipmap[t] = ep(C.Counter(v).most_common(1)[0][0])
for t, rs in TR.items():
    v = [r[1] for r in rs if r[1]]
    if v and t not in tipmap: tipmap[t] = ep(C.Counter(v).most_common(1)[0][0])
MONS = {m: i + 1 for i, m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}
def parse_tip(s, ticker):
    s = str(s).strip()
    try:
        if re.match(r'\d{4}-\d\d-\d\dT', s): return ep(s)
        m = re.match(r'[A-Za-z]{3} ([A-Za-z]{3}) (\d+) (\d+):(\d\d) (AM|PM) PT', s)
        if m:
            h = int(m.group(3)) % 12 + (12 if m.group(5) == 'PM' else 0)
            return dt.datetime(2026, MONS[m.group(1)], int(m.group(2)), h, int(m.group(4)), tzinfo=Lb.PT).timestamp()
        m = re.match(r'(\d+):(\d\d) (AM|PM) PT', s); d = Lb.tdate(ticker)
        if m and d:
            h = int(m.group(1)) % 12 + (12 if m.group(3) == 'PM' else 0); return dt.datetime(d.year, d.month, d.day, h, int(m.group(2)), tzinfo=Lb.PT).timestamp()
    except Exception: return None
    return None
MODE = os.environ.get('EXP299_MODE', 'posted')
rows = [json.loads(l) for l in open(os.path.join(Lb.ROOT, 'research', 'bankroll_scaling', 'safe_leg_requote_log.jsonl')) if l.strip()]
drop = C.Counter(); obs = []
BAR = (dt.date(2026, 11, 28), dt.date(2026, 11, 29))
for r in rows:
    pm = r.get('posted_mult') if MODE == 'posted' else (r.get('quoted_mult') or (1 / r['best_yes'] if r.get('best_yes') else None)); L = r.get('legs')
    if not pm or pm <= 0 or not r.get('ts_pt'): drop['no posted_mult/ts'] += 1; continue
    if not isinstance(L, list) or len(L) < 2: drop['no legs'] += 1; continue
    if not all(isinstance(g, dict) for g in L): drop['legs are strings (no asks)'] += 1; continue
    legs = []; ok = True
    for g in L:
        t = g.get('ticker') or g.get('t'); sd = (g.get('side') or 'yes').lower(); a = None
        for f in ('ask', 'live_ask', 'pool_ask', 'ask_at_place'):
            if g.get(f) is not None: a = float(g[f]); break
        if not t or a is None or not (0 < a <= 1): ok = False; break
        tp = None
        for f in ('tip', 'kickoff'):
            if g.get(f): tp = parse_tip(g[f], t); break
        if tp is None: tp = tipmap.get(t)
        legs.append((t, sd, a, tp))
    if not ok: drop['leg without ask'] += 1; continue
    tips = [x[3] for x in legs if x[3] is not None]
    if len(tips) < 0.8 * len(legs): drop['<80% legs with tip'] += 1; continue
    ts = ep(r['ts_pt']); lead = (min(tips) - ts) / 3600
    if lead <= 0: drop['in-play (lead<=0)'] += 1; continue
    y = float(np.log(pm * np.prod([x[2] for x in legs])))
    key = tuple(sorted((x[0], x[1]) for x in legs)); d = dt.datetime.fromtimestamp(ts, Lb.PT).date()
    gd = [Lb.tdate(x[0]) for x in legs]
    barred = d in BAR or any(g in BAR for g in gd if g)
    o = dict(key=key, source=r.get('source'), ts=ts, date=d, lead=lead, n=len(legs), y=y, pm=pm, barred=barred, event=r.get('event'), rfq=r.get('rfq'), fill=r.get('fill_yes_price'), prod=float(np.prod([x[2] for x in legs])))
    obs.append(o)
OUT = dict(rows_total=len(rows), dropped=dict(drop), usable_rows=len(obs))
first = {}
for o in sorted(obs, key=lambda x: x['ts']):
    k = (o['key'], o['source'])
    if k not in first: first[k] = o
col = list(first.values()); OUT['collapsed_obs'] = len(col); OUT['distinct_combos_all'] = len({o['key'] for o in col})
NB = [o for o in col if not o['barred']]; BR = [o for o in col if o['barred']]
def meta(x):
    d = sorted({o['date'] for o in x}); return dict(n=len(x), distinct_combos=len({o['key'] for o in x}), date_min=str(d[0]) if d else None, date_max=str(d[-1]) if d else None, n_days=len(d), TOO_SHORT=len(d) < 14 or len({o['key'] for o in x}) < 60)
def ols(x, cap=None):
    x = [o for o in x if cap is None or o['lead'] <= cap]
    if len(x) < 8: return None
    X = np.array([[1, o['lead'], o['n']] for o in x]); y = np.array([o['y'] for o in x]); b = np.linalg.lstsq(X, y, rcond=None)[0]
    g = collections.defaultdict(list)
    for i, o in enumerate(x): g[o['date']].append(i)
    G = list(g.values()); rng = np.random.default_rng(345); bs = []
    for _ in range(2000):
        idx = np.concatenate([G[j] for j in rng.integers(0, len(G), len(G))])
        try: bs.append(np.linalg.lstsq(X[idx], y[idx], rcond=None)[0][1] * 10)
        except Exception: pass
    return dict(n=len(x), b_lead_per10h=round(float(b[1] * 10), 4), ci_date_cluster=[round(float(q), 4) for q in np.percentile(bs, [2.5, 97.5])], c_per_leg=round(float(b[2]), 4), intercept=round(float(b[0]), 4))
def bucket(x):
    out = {}
    X = np.array([[1, o['n']] for o in x]); y = np.array([o['y'] for o in x]); bn = np.linalg.lstsq(X, y, rcond=None)[0] if len(x) > 3 else None
    for nm, lo, hi in (('<=3h', 0, 3), '3-8h 3 8'.split() and ('3-8h', 3, 8), ('8-18h', 8, 18), ('>18h', 18, 1e9)):
        z = [o for o in x if lo < o['lead'] <= hi]
        if not z: out[nm] = dict(n=0); continue
        out[nm] = dict(n=len(z), distinct_combos=len({o['key'] for o in z}), mean_y=round(float(np.mean([o['y'] for o in z])), 4), mean_y_per_leg=round(float(np.mean([o['y'] / o['n'] for o in z])), 4), mean_n_legs=round(float(np.mean([o['n'] for o in z])), 1),
                       mean_resid_after_nlegs=round(float(np.mean([o['y'] - (bn[0] + bn[1] * o['n']) for o in z])), 4) if bn is not None else None, dates=sorted({str(o['date']) for o in z})[:1] + sorted({str(o['date']) for o in z})[-1:])
    return out
OUT['PRIMARY_nonbarred'] = dict(meta=meta(NB), ols_all=ols(NB), ols_cap36h=ols(NB, 36), buckets=bucket(NB) if NB else None)
OUT['barred_shown_only'] = dict(meta=meta(BR), ols_all=ols(BR), buckets=bucket(BR) if BR else None)
OUT['all_incl_barred_descriptive'] = dict(meta=meta(col), ols_all=ols(col))
# fills
fl = [dict(o, y=float(np.log(o['prod'] / o['fill']))) for o in col if o['fill'] and o['event'] in ('accept_fill', 'accept_fill_reconstructed') and not o['barred']]
OUT['fill_crosscheck_nonbarred'] = dict(meta=meta(fl) if fl else None, ols=ols(fl) if len(fl) >= 20 else 'n<20', buckets=bucket(fl) if fl else None)
a = OUT['PRIMARY_nonbarred']; m = a['meta']; o = a['ols_all']
OUT['VERDICT'] = dict(distinct_combos=m['distinct_combos'], n_days=m['n_days'], TOO_SHORT=m['TOO_SHORT'], b_per10h=o and o['b_lead_per10h'], ci=o and o['ci_date_cluster'],
                      markup_grows_with_lead=bool(o and not m['TOO_SHORT'] and o['b_lead_per10h'] < 0 and o['ci_date_cluster'][1] < 0))
json.dump(OUT, open(os.path.join(H, 'exp299_results.json' if MODE == 'posted' else 'exp299_quoted_results.json'), 'w'), indent=1, default=str)
print(json.dumps(OUT, indent=1, default=str)[:6000])
