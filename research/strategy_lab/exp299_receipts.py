#!/usr/bin/env python3
"""Exp 299 addendum 2: receipt-based combo markup by lead. Spec exp299_ADDENDUM2_receipts.md. PAPER, read-only."""
import os, sys, json, glob, collections, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('EXP299_MODE', 'posted')
import exp298_lib as Lb
H = Lb.H; ep = Lb.ep
S = json.load(open(os.path.join(H, 'exp298_data', 'quotes_snap.json'))); TR = json.load(open(os.path.join(H, 'exp298_data', 'quotes_trk.json')))
tipmap = {}
for src in (S, TR):
    for t, rs in src.items():
        v = [r[1] for r in rs if r[1]]
        if v and t not in tipmap: tipmap[t] = ep(collections.Counter(v).most_common(1)[0][0])
BAR = (dt.date(2026, 11, 28), dt.date(2026, 11, 29)); obs = []; drop = collections.Counter(); nrec = 0
for f in sorted(glob.glob(os.path.join(Lb.ROOT, 'data', 'real_bets', '*.json'))):
    try: d = json.load(open(f))
    except Exception: continue
    if not isinstance(d, dict) or not d.get('fill_yes_price') or not d.get('ts_pt'): continue
    nrec += 1; L = d.get('legs') or []
    if len(L) < 2: drop['<2 legs'] += 1; continue
    asks = []; tips = []
    for g in L:
        t = g.get('ticker') or g.get('t'); a = None
        for k in ('side_ask', 'ask', 'ask_at_place', 'live_ask'):
            if g.get(k) is not None: a = float(g[k]); break
        asks.append(a)
        tp = tipmap.get(t)
        if tp is None and g.get('tip_time'):
            try: tp = ep(g['tip_time'])
            except Exception: tp = None
        tips.append(tp)
    if any(a is None or not (0 < a <= 1) for a in asks): drop['leg without ask'] += 1; continue
    if sum(1 for x in tips if x) < 0.8 * len(L): drop['<80% tips'] += 1; continue
    ts = ep(d['ts_pt']); lead = (min(x for x in tips if x) - ts) / 3600
    if lead <= 0: drop['in-play'] += 1; continue
    y = float(np.log(np.prod(asks) / float(d['fill_yes_price']))); dd = dt.datetime.fromtimestamp(ts, Lb.PT).date()
    gd = [Lb.tdate(g.get('ticker') or g.get('t') or '') for g in L]
    key = d.get('mve') or d.get('ticker')
    obs.append(dict(key=key, date=dd, lead=lead, n=len(L), y=y, barred=dd in BAR or any(g in BAR for g in gd if g), tag=d.get('tag'), file=os.path.basename(f)))
uniq = {}
for o in sorted(obs, key=lambda x: x['lead']): uniq.setdefault(o['key'], o)
obs = list(uniq.values())
def meta(x):
    d = sorted({o['date'] for o in x}); return dict(n=len(x), distinct_combos=len({o['key'] for o in x}), date_min=str(d[0]) if d else None, date_max=str(d[-1]) if d else None, n_days=len(d), TOO_SHORT=len(d) < 14 or len(x) < 60)
def ols(x):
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
    out = {}; X = np.array([[1, o['n']] for o in x]); y = np.array([o['y'] for o in x]); bn = np.linalg.lstsq(X, y, rcond=None)[0]
    for nm, lo, hi in (('<=3h', 0, 3), ('3-8h', 3, 8), ('8-18h', 8, 18), ('>18h', 18, 1e9)):
        z = [o for o in x if lo < o['lead'] <= hi]
        out[nm] = dict(n=0) if not z else dict(n=len(z), mean_y=round(float(np.mean([o['y'] for o in z])), 4), mean_n_legs=round(float(np.mean([o['n'] for o in z])), 1), mean_y_per_leg=round(float(np.mean([o['y'] / o['n'] for o in z])), 4),
                                               mean_resid_after_nlegs=round(float(np.mean([o['y'] - (bn[0] + bn[1] * o['n']) for o in z])), 4), dates=[str(min(o['date'] for o in z)), str(max(o['date'] for o in z))])
    return out
NB = [o for o in obs if not o['barred']]; BR = [o for o in obs if o['barred']]
OUT = dict(receipts_with_fill_and_ts=nrec, dropped=dict(drop), usable=len(obs), PRIMARY_nonbarred=dict(meta=meta(NB), ols=ols(NB), buckets=bucket(NB) if len(NB) > 3 else None),
           barred_shown_only=dict(meta=meta(BR), ols=ols(BR), buckets=bucket(BR) if len(BR) > 3 else None), mean_y_all=round(float(np.mean([o['y'] for o in obs])), 4) if obs else None)
o = OUT['PRIMARY_nonbarred']['ols']; m = OUT['PRIMARY_nonbarred']['meta']
OUT['VERDICT'] = dict(n=m['n'], n_days=m['n_days'], TOO_SHORT=m['TOO_SHORT'], b_per10h=o and o['b_lead_per10h'], ci=o and o['ci_date_cluster'], markup_grows_with_lead=bool(o and not m['TOO_SHORT'] and o['b_lead_per10h'] < 0 and o['ci_date_cluster'][1] < 0))
json.dump(OUT, open(os.path.join(H, 'exp299_receipts_results.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
