#!/usr/bin/env python3
"""Exp 287 (V-325b): same-game share vs RFQ quote ratio, read-only on c1_rfq_quotes.json. Spec exp287_SPEC_v325b_rfq_samegame.md (hash exp287_SHA256.txt)."""
import os, json, math, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); rows = []; cov = collections.Counter()
for x in json.load(open(os.path.join(H, 'c1_rfq_quotes.json'))):
    L = x.get('legs')
    if not L or x.get('ratio') is None: cov['no_legs_or_ratio'] += 1; continue
    n = L['n_legs']
    if not (2 <= n <= 10): cov['n_legs_out'] += 1; continue
    if L.get('log_posted') is None: cov['no_log_posted'] += 1; continue
    g = collections.Counter(t[0].split('-')[1] for t in L['tickers']); pairs = sum(k * (k - 1) // 2 for k in g.values()); sg = pairs / (n * (n - 1) / 2)
    rows.append(dict(rfq=x['rfq'], r=x['ratio'], lr=math.log(x['ratio']), n=n, lp=L['log_posted'], sg=sg, kind='best_quote' if x['best_quote_ratio'] is not None else 'filled', date=x.get('date'), placed=x['placed'])); cov['ok'] += 1
def ols(R):
    A = np.array([[1, z['n'], z['lp'], z['sg']] for z in R]); y = np.array([z['lr'] for z in R]); return np.linalg.lstsq(A, y, rcond=None)[0]
b = ols(rows); rng = np.random.default_rng(20261209); bs = []
for _ in range(2000):
    ix = rng.integers(0, len(rows), len(rows)); bs.append(ols([rows[i] for i in ix])[3])
out = dict(coverage=dict(cov), n=len(rows), n_sg=sum(z['sg'] > 0 for z in rows), n_one=sum(z['sg'] == 0 for z in rows), coef=dict(b0=round(float(b[0]), 4), n_legs=round(float(b[1]), 4), log_posted=round(float(b[2]), 4), sg=round(float(b[3]), 4)), sg_CI95=[round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)], cells=1)
def med(S): return dict(n=len(S), median_ratio=round(float(np.median([z['r'] for z in S])), 4) if S else None)
out['desc'] = {f'{lab}_{grp}': med([z for z in rows if z['sg'] == 0 if grp == 'ONE' or True][:0] or [z for z in rows if (lo <= z['n'] <= hi) and ((z['sg'] == 0) == (grp == 'ONE'))]) for lab, lo, hi in (('legs2-4', 2, 4), ('legs5-10', 5, 10)) for grp in ('ONE', 'SG')}
out['desc_kind'] = {k: med([z for z in rows if z['kind'] == k]) for k in ('best_quote', 'filled')}
dates = sorted({z['date'] for z in rows if z['date']}); out['dates'] = dict(date_min=dates[0] if dates else None, date_max=dates[-1] if dates else None, n_dates_with_date_field=len(dates), n_rows_without_date=sum(1 for z in rows if not z['date']))
json.dump(out, open(os.path.join(H, 'exp287_results.json'), 'w'), indent=1); print(json.dumps(out, indent=1))
