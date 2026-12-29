#!/usr/bin/env python3
"""Strategy Lab Exp 6 (cycle 3, Nov 28 2026 ~10:30 PM PT). Hypothesis SCH-P04 (research/scout/hypotheses.jsonl; overlaps Ideas Bot IDEA-22).
PAPER ONLY, read-only. Claim: Kalshi combo markup over product-of-asks is ~0 for 2-4 legs and grows ~3%/leg past ~4-5
(Moshrefi 2026, b~0.029); engine/parlay_rules.py's flat FITTED_MARKUP=1.1006 is the wrong shape.

Data: research/strategy_lab/c1_rfq_quotes.json (rows with date, legs, 0<ratio<=1.2; same filter as Exp 1) + 2-leg quote-only
sets in research/bankroll_scaling/safe_leg_requote_log.jsonl (Nov 28 22:02 PT). ratio = quoted multiplier / posted multiplier
(posted = 1/prod(asks)); markup = 1/ratio. Target y = ln(ratio).
Models (fixed before looking at test):
  M0 engine flat: y = -ln(1.1006)
  M1 SCH-P04 prior (no fitting): y = 0 if n<=4 else -0.029*(n-4)
  M2 fit y = a + b*n
  M3 fit y = a + b*ln(posted)
  M4 fit y = a + b*n + c*ln(posted) + d*same_game(max_per_game>1)
  M5 fit y = a + b*max(n-4,0)   (P04 shape, slope refit)
Primary test: chronological split by date (first ~70% of dates = train). Secondary: expanding-window rolling origin (each test date
predicted from all earlier dates, starting after 10 train dates). Metric: MAE of y (and of markup) on test; paired differences
vs M0 and vs M3 with 95% date-cluster bootstrap CIs (4000 reps, seed 20261128). Short-combo check: residual of each model on n<=7.
"""
import json, os, math, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H))
rng = np.random.default_rng(20261128)
R = []
for r in json.load(open(f'{H}/c1_rfq_quotes.json')):
    L = r.get('legs')
    if r.get('date') and L and L.get('log_posted') is not None and r.get('ratio') and 0 < r['ratio'] <= 1.2:
        R.append(dict(date=r['date'], n=L['n_legs'], lp=L['log_posted'], sg=int(L['max_per_game'] > 1), y=math.log(r['ratio']), src='c1_rfq', id=r['rfq']))
excluded_gt12 = sum(1 for r in json.load(open(f'{H}/c1_rfq_quotes.json')) if r.get('ratio') and r['ratio'] > 1.2)
for line in open(os.path.join(ROOT, 'research/bankroll_scaling/safe_leg_requote_log.jsonl')):
    d = json.loads(line)
    if not isinstance(d, dict) or 'sets' not in d: continue
    for s in d['sets']:
        if isinstance(s, dict) and s.get('quoted_mult') and s.get('posted_mult'):
            games = {t.split('-')[1] for t in s['legs']}
            R.append(dict(date=d['ts_pt'][:10], n=len(s['legs']), lp=math.log(s['posted_mult']), sg=int(len(games) < len(s['legs'])),
                          y=math.log(s['quoted_mult'] / s['posted_mult']), src='requote_log', id=s['rfq']))
R.sort(key=lambda r: r['date'])
dates = sorted({r['date'] for r in R})
def X(rows, m):
    n = np.array([r['n'] for r in rows], float); lp = np.array([r['lp'] for r in rows]); sg = np.array([r['sg'] for r in rows], float); one = np.ones(len(rows))
    return {'M2': np.c_[one, n], 'M3': np.c_[one, lp], 'M4': np.c_[one, n, lp, sg], 'M5': np.c_[one, np.maximum(n - 4, 0)]}[m]
def predict(tr, te):
    out = {'M0': np.full(len(te), -math.log(1.1005943209333042)),
           'M1': np.array([0.0 if r['n'] <= 4 else -0.029 * (r['n'] - 4) for r in te])}
    ytr = np.array([r['y'] for r in tr]); coefs = {}
    for m in ('M2', 'M3', 'M4', 'M5'):
        b = np.linalg.lstsq(X(tr, m), ytr, rcond=None)[0]; coefs[m] = [round(float(x), 4) for x in b]; out[m] = X(te, m) @ b
    return out, coefs
MODELS = ['M0', 'M1', 'M2', 'M3', 'M4', 'M5']
def evaluate(te, P, label):
    y = np.array([r['y'] for r in te]); d = np.array([r['date'] for r in te]); ud = sorted(set(d)); idx = {u: np.where(d == u)[0] for u in ud}
    err = {m: np.abs(P[m] - y) for m in MODELS}; errm = {m: np.abs(np.exp(-P[m]) - np.exp(-y)) for m in MODELS}
    res = dict(label=label, n=len(te), dates=len(ud), mae_lnratio={m: round(float(err[m].mean()), 4) for m in MODELS},
               mae_markup={m: round(float(errm[m].mean()), 4) for m in MODELS}, bias_lnratio={m: round(float((P[m] - y).mean()), 4) for m in MODELS})
    B = []
    for _ in range(4000):
        s = np.concatenate([idx[ud[j]] for j in rng.integers(0, len(ud), len(ud))]); B.append({m: err[m][s].mean() for m in MODELS})
    for ref in ('M0', 'M3'):
        res[f'mae_diff_vs_{ref}_ci95'] = {m: [round(float(err[m].mean() - err[ref].mean()), 4), round(float(np.percentile([b[m] - b[ref] for b in B], 2.5)), 4),
                                            round(float(np.percentile([b[m] - b[ref] for b in B], 97.5)), 4)] for m in MODELS if m != ref}
    sh = [i for i, r in enumerate(te) if r['n'] <= 7]
    res['short_n_le7'] = dict(n=len(sh), obs_markup=[round(math.exp(-te[i]['y']), 4) for i in sh], n_legs=[te[i]['n'] for i in sh],
                              pred_markup={m: [round(float(math.exp(-P[m][i])), 4) for i in sh] for m in MODELS})
    return res
out = dict(paper_only=True, hypothesis='SCH-P04', n_rows=len(R), excluded_ratio_gt_1_2=excluded_gt12, dates=len(dates),
           rows_by_nlegs={'|'.join(k): v for k, v in sorted(collections.Counter(('2-4' if r['n'] <= 4 else '5-7' if r['n'] <= 7 else '8-12' if r['n'] <= 12 else '13-20' if r['n'] <= 20 else '21-40' if r['n'] <= 40 else '41+', 'SG' if r['sg'] else 'XG') for r in R).items())})
# descriptive: median markup by leg bucket (all data)
bk = collections.defaultdict(list)
for r in R: bk['2-4' if r['n'] <= 4 else '5-7' if r['n'] <= 7 else '8-12' if r['n'] <= 12 else '13-20' if r['n'] <= 20 else '21-40' if r['n'] <= 40 else '41+'].append(math.exp(-r['y']))
out['median_markup_by_bucket'] = {k: dict(n=len(v), median=round(float(np.median(v)), 3), q25=round(float(np.percentile(v, 25)), 3), q75=round(float(np.percentile(v, 75)), 3)) for k, v in bk.items()}
cut = dates[int(round(0.7 * len(dates)))]
tr = [r for r in R if r['date'] < cut]; te = [r for r in R if r['date'] >= cut]
P, coefs = predict(tr, te)
out['chrono'] = dict(train=f'{dates[0]}..{max(r["date"] for r in tr)}', test=f'{cut}..{dates[-1]}', n_train=len(tr), coef_train=coefs) | evaluate(te, P, 'chrono 70/30 by date')
# rolling origin
te_all, P_all = [], {m: [] for m in MODELS}
for k in range(10, len(dates)):
    trk = [r for r in R if r['date'] < dates[k]]; tek = [r for r in R if r['date'] == dates[k]]
    Pk, _ = predict(trk, tek); te_all += tek
    for m in MODELS: P_all[m] += list(Pk[m])
out['rolling'] = evaluate(te_all, {m: np.array(v) for m, v in P_all.items()}, f'expanding window, test dates {dates[10]}..{dates[-1]}')
_, coefs_all = predict(R, R[:1]); out['coef_all_data'] = coefs_all
json.dump(out, open(f'{H}/exp6_results.json', 'w'), indent=1)
print(json.dumps({k: v for k, v in out.items()}, indent=1))
