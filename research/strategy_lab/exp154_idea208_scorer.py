#!/usr/bin/env python3
"""Exp 154 IDEA-208 forward scorer (FROZEN with exp154_idea208_forward_spec.md). PAPER / READ-ONLY: reads exp147_ticket_legs.json and
data/real_kalshi_combos.jsonl, writes only exp154_idea208_forward_results.json (or --out). No network, no RFQ, no DB.
Usage:  python3 exp154_idea208_scorer.py            # real look: receipts with ts_pt date >= 2026-12-03 (PT)
        python3 exp154_idea208_scorer.py --start 2026-12-02 --out /tmp/dry.json   # DRY RUN of the mechanics only, never a look
Definitions (all frozen):
 * Curves: BOOK_LL = min(1, exp(1.3599 - 0.3173 ln posted)); BOOK_PW = exp(interp(ln posted, [2.278,4.074,5.195,6.405,7.384,9.091], ln[.8752,.8236,.7793,.6545,.3554,.0635])).
 * New receipts = jsonl rows with numeric filled_pct_of_posted and posted_mult, ts_pt date >= start, ordered by ts_pt. FIRST-20 = the first 20 with posted >= 100.
 * Test 1 (frequency): share of FIRST-20 whose filled_pct_of_posted > BOOK_LL(posted). Pass needs >= 14 of 20 (n=20 required; otherwise INCOMPLETE).
 * Test 2 (regime flag at 500x+): ln PCT = a + b ln posted + c flag on BOOK (550 fills, exp147_ticket_legs.json) + all receipts with date >= 2026-11-30
   (Nov 28-29 removed, barred), restricted to posted >= 1000; flag = date >= 2026-11-30; stratified day-cluster bootstrap B=2000 seed 208.
   Pass needs c CI lower > 0 with >= 6 NEW (date >= 2026-12-03) receipts at posted >= 1000 on >= 2 distinct new days (Dec 2 is in-sample and does not count toward the minimum); otherwise TOO THIN (no pass).
 * PASS only if Test 1 AND Test 2 pass. Everything else is NO PASS / INCOMPLETE / TOO THIN. n_days < 14 is always printed as IDEA-56 TOO SHORT."""
import os, sys, json, math, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
args = sys.argv[1:]; START = '2026-12-03'; OUTP = os.path.join(H, 'exp154_idea208_forward_results.json')
if '--start' in args: START = args[args.index('--start') + 1]
if '--out' in args: OUTP = args[args.index('--out') + 1]
A0, B0 = 1.3599, -0.3173
PW_X = [2.278, 4.074, 5.195, 6.405, 7.384, 9.091]; PW_Y = [.8752, .8236, .7793, .6545, .3554, .0635]
def pw(lp): return float(math.exp(np.interp(lp, PW_X, np.log(PW_Y))))
def ll(lp): return min(1.0, math.exp(A0 + B0 * lp))
rows = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl'))]
def pday(r): return str(r.get('ts_pt') or r.get('placed_at') or '')[:10]
rc = [r for r in rows if isinstance(r.get('filled_pct_of_posted'), (int, float)) and isinstance(r.get('posted_mult'), (int, float)) and pday(r) >= START]
rc.sort(key=lambda r: str(r.get('ts_pt') or r.get('placed_at')))
rec = [dict(day=pday(r), ts=str(r.get('ts_pt')), tag=r.get('tag'), posted=r['posted_mult'], actual=r['filled_pct_of_posted'], n_legs=r.get('n_legs'), lp=math.log(r['posted_mult']), y=math.log(r['filled_pct_of_posted'])) for r in rc]
OUT = collections.OrderedDict(start=START, n_new=len(rec), days=sorted({r['day'] for r in rec}), n_days=len({r['day'] for r in rec}))
OUT['IDEA56'] = dict(date_min=min((r['day'] for r in rec), default=None), date_max=max((r['day'] for r in rec), default=None), n_days=OUT['n_days'], n_games='not computable from receipts', TOO_SHORT=OUT['n_days'] < 14)
first = [r for r in rec if r['posted'] >= 100][:20]
for r in first: r['book_ll'] = round(ll(r['lp']), 4); r['book_pw'] = round(pw(r['lp']), 4); r['above_ll'] = bool(r['actual'] > ll(r['lp'])); r['above_pw'] = bool(r['actual'] > pw(r['lp']))
t1 = dict(n_first=len(first), above_loglinear=sum(r['above_ll'] for r in first), above_piecewise=sum(r['above_pw'] for r in first), rows=first)
t1['status'] = 'INCOMPLETE (needs 20 receipts with posted >= 100)' if len(first) < 20 else ('PASS' if t1['above_loglinear'] >= 14 else 'NO PASS'); OUT['test1_frequency'] = t1
# test 2
rng = np.random.default_rng(208); B = 2000
D = json.load(open(os.path.join(H, 'exp147_ticket_legs.json'))); pool = []
for t in D:
    if t['barred'] is False and len(t['legs']) >= 2 and all(L['ask'] for L in t['legs']):
        lp = -sum(math.log(L['ask']) for L in t['legs']); pool.append(dict(day=t['night'], lp=lp, y=math.log(math.prod(L['ask'] for L in t['legs']) / t['p_fill']), posted=math.exp(lp)))
allrec = [dict(day=pday(r), lp=math.log(r['posted_mult']), y=math.log(r['filled_pct_of_posted']), posted=r['posted_mult']) for r in rows
          if isinstance(r.get('filled_pct_of_posted'), (int, float)) and isinstance(r.get('posted_mult'), (int, float)) and pday(r) >= '2026-11-30']
seen = {b['day'] for b in pool}
pool = [p for p in pool if p['day'] >= '2025-11-26'] + allrec
hi = [p for p in pool if p['posted'] >= 1000]; flag = lambda d: d >= '2026-11-30'
def des(rs): f = np.array([flag(r['day']) for r in rs], float); return np.column_stack([np.ones(len(rs)), [r['lp'] for r in rs], f]), np.array([r['y'] for r in rs]), f
def fit(rs): X, y, _ = des(rs); return np.linalg.lstsq(X, y, rcond=None)[0]
g = collections.defaultdict(list)
for r in hi: g[(flag(r['day']), r['day'])].append(r)
pre = [k for k in g if not k[0]]; post = [k for k in g if k[0]]
n_post = sum(len(g[k]) for k in post); post_days = sorted(k[1] for k in post)
new_hi = [r for r in hi if r['day'] >= '2026-12-03']
t2 = dict(n=len(hi), n_post=n_post, post_days=post_days, n_new_hi=len(new_hi), new_days=sorted({r['day'] for r in new_hi}), date_min=min(r['day'] for r in hi), date_max=max(r['day'] for r in hi))
if n_post >= 2 and len(pre) >= 10:
    b = fit(hi); bs = []
    for _ in range(B):
        ks = [pre[i] for i in rng.integers(0, len(pre), len(pre))] + [post[i] for i in rng.integers(0, len(post), len(post))]
        bs.append(fit([r for k in ks for r in g[k]])[2])
    lo, up = float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
    t2.update(c_flag=round(float(b[2]), 4), ci=[round(lo, 4), round(up, 4)], ratio=round(math.exp(b[2]), 3), ratio_ci=[round(math.exp(lo), 3), round(math.exp(up), 3)])
    t2['status'] = 'TOO THIN' if (len(new_hi) < 6 or len({r['day'] for r in new_hi}) < 2) else ('PASS' if lo > 0 else 'NO PASS')
else: t2['status'] = 'TOO THIN'
OUT['test2_flag_500x_plus'] = t2
OUT['VERDICT'] = 'PASS' if (t1['status'] == 'PASS' and t2['status'] == 'PASS') else 'NO PASS / INCOMPLETE (test1 %s; test2 %s)' % (t1['status'], t2['status'])
json.dump(OUT, open(OUTP, 'w'), indent=1); print(json.dumps({k: v for k, v in OUT.items() if k != 'test1_frequency'}, indent=1)); print('test1:', {k: v for k, v in t1.items() if k != 'rows'})
