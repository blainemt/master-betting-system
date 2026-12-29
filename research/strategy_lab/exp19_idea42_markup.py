#!/usr/bin/env python3
"""Strategy Lab Exp 19 (IDEA-2026-11-29-42 step 1): markup ratio = all-in price paid per $1 payout (stake/max_payout)
/ product of leg asks (prod_ask, or ask_joint where logged). Read-only on data/real_kalshi_combos.jsonl. Descriptive only:
no outcome data exists on these rows (won/result empty), so no realized-return test. PAPER / RESEARCH ONLY."""
import json, os, collections, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl'))]
T = []
for r in rows:
    pa = r.get('ask_joint') or r.get('prod_ask'); mp = r.get('max_payout'); sk = r.get('stake')
    if not pa or not mp or not sk: continue
    T.append(dict(id=r.get('id'), date=(r.get('placed_at') or '')[:10], size=r.get('size'), ingame=bool(r.get('in_game') or r.get('in_game_legs')),
                  pp=sk / mp, pa=pa, ratio=(sk / mp) / pa, fpp=r.get('fill_pct_of_posted') or r.get('filled_pct_of_posted'), mode=r.get('mode'), construction=r.get('construction')))
P = [t for t in T if not t['ingame']]
def q(v): v = np.array(v); return dict(n=int(len(v)), median=round(float(np.median(v)), 3), p25=round(float(np.percentile(v, 25)), 3), p75=round(float(np.percentile(v, 75)), 3))
def boot_med(v, B=4000, seed=19):
    v = np.array(v); r = np.random.default_rng(seed); m = np.sort([np.median(v[r.integers(0, len(v), len(v))]) for _ in range(B)])
    return [round(float(m[int(.025 * B)]), 3), round(float(m[int(.975 * B)]), 3)]
res = dict(exp='Exp 19', idea='IDEA-2026-11-29-42', paper_only=True, n_rows_total=len(rows), n_with_ratio=len(T), n_pregame=len(P))
res['pregame_all'] = dict(q([t['ratio'] for t in P]), median_ci=boot_med([t['ratio'] for t in P]))
res['share_ratio_gt_1_5'] = round(float(np.mean([t['ratio'] > 1.5 for t in P])), 3)
res['share_ratio_lt_1'] = round(float(np.mean([t['ratio'] < 1 for t in P])), 3)
buck = collections.defaultdict(list)
for t in P:
    s = t['size']
    b = 'unknown' if s is None else '<=10' if s <= 10 else '11-20' if s <= 20 else '21-35' if s <= 35 else '36-50' if s <= 50 else '>50'
    buck[b].append(t['ratio'])
res['by_size'] = {b: dict(q(v), median_ci=boot_med(v) if len(v) >= 5 else None) for b, v in sorted(buck.items())}
S = [(t['size'], t['ratio']) for t in P if t['size']]
if len(S) > 5:
    a = np.array(S, float); rk = lambda x: np.argsort(np.argsort(x)); res['spearman_size_vs_ratio'] = dict(n=len(S), rho=round(float(np.corrcoef(rk(a[:, 0]), rk(a[:, 1]))[0, 1]), 3))
F = [(t['fpp'], t['ratio']) for t in P if t['fpp']]
res['fill_pct_of_posted_vs_1_over_ratio'] = dict(n=len(F), median_fpp=round(float(np.median([f for f, _ in F])), 3) if F else None)
res['by_month'] = {m: q([t['ratio'] for t in P if t['date'][:7] == m]) for m in sorted(set(t['date'][:7] for t in P))}
res['outliers_ratio_gt_10'] = [dict(id=t['id'], date=t['date'], size=t['size'], ratio=round(t['ratio'], 1), prod_ask=t['pa']) for t in P if t['ratio'] > 10]
res['rows'] = [dict(t, ratio=round(t['ratio'], 4)) for t in T]
json.dump(res, open(os.path.join(ROOT, 'research/strategy_lab/exp19_idea42_results.json'), 'w'), indent=1, default=str)
for k, v in res.items():
    if k != 'rows': print(k, v)
