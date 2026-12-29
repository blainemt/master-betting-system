"""Extra diagnostics for RESULTS.md: totals pace, >=0.89 calibration, in-sample totals grid. python3 research/model_v2/extra_diag.py"""
import sys, os, json, math, collections
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, ROOT)
from research.model_v2 import live_eval as L, live_v2 as V
def wilson(k, n, z=1.96):
    if n == 0: return (None, None)
    p = k/n; d = 1+z*z/n; c = (p+z*z/(2*n))/d; h = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d; return (round(c-h, 3), round(c+h, 3))
rows, F = L.load(); out = {}
tot = [r for r in rows if r['sub'] == 'total']
b = collections.defaultdict(list)
for r in tot:
    el = 48-r['rem_game']
    if el < 6: continue
    ratio = (r['cur']/el)/(r['pre_total']/48); b[min(1.3, max(0.8, round(ratio*10)/10))].append(r)
out['totals_by_pace_ratio'] = [dict(pace_ratio=k, n_mkts=round(sum(r['w'] for r in v), 1), mean_est=round(sum(r['w']*r['est'] for r in v)/sum(r['w'] for r in v), 3), mean_mid=round(sum(r['w']*r['mid'] for r in v)/sum(r['w'] for r in v), 3), hit=round(sum(r['w']*r['y'] for r in v)/sum(r['w'] for r in v), 3)) for k, v in sorted(b.items())]
grid = []
for k in (1.0, 1.25, 1.5, 2.0):
    for a in (0.0, 0.1, 0.3, 0.5):
        L.gl_recompute(tot, dict(sd_mult=k, shrink=.12, pace_w=a)); grid.append(dict(sd_mult=k, pace_w=a, ll_mw=round(L.score(tot, 'est3')['ll_mw'], 4)))
out['totals_grid_in_sample'] = grid; out['totals_mid_ll'] = round(L.score(tot, 'mid')['ll_mw'], 4); out['totals_est_ll'] = round(L.score(tot, 'est')['ll_mw'], 4)
# final totals vs pregame
out['final_vs_pregame_total'] = {g: dict(final=sum(F[g]['_score'].values()), pregame=next((r['pre_total'] for r in tot if r['game'] == g), None)) for g in F if g != 'DAL@HOU'}
# >= 0.89 calibration, market-level (first scan where est first >= .89 per ticker, plus all-rows weighted)
cal = {}
for kind in ('prop', 'game_line'):
    for key in ('est', 'mid', 'ask'):
        first = {}
        for r in sorted(rows, key=lambda r: r['scan_ts']):
            if r['kind2'] == kind and r[key] >= 0.89 and r['ticker'] not in first: first[r['ticker']] = r
        v = list(first.values()); k = sum(r['y'] for r in v); n = len(v)
        sub = [r for r in v if r['ask'] <= 0.90]
        cal[f'{kind}:{key}>=0.89'] = dict(n_markets=n, mean_p=round(sum(r[key] for r in v)/n, 3) if n else None, hit=round(k/n, 3) if n else None, wilson95=wilson(k, n),
            mean_ask=round(sum(r['ask'] for r in v)/n, 3) if n else None, n_games=len({r['game'] for r in v}),
            with_ask_le_90=dict(n=len(sub), hit=round(sum(r['y'] for r in sub)/len(sub), 3) if sub else None, wilson95=wilson(sum(r['y'] for r in sub), len(sub)), mean_ask=round(sum(r['ask'] for r in sub)/len(sub), 3) if sub else None))
out['cal_ge_089_first_crossing'] = cal
# v2 prop (w=.5) >= .89 with ask <= .90
first = {}
for r in sorted(rows, key=lambda r: r['scan_ts']):
    if r['kind2'] == 'prop':
        p = V.blend(r['est'], r['mid'], 0.5)
        if p >= .89 and r['ask'] <= .90 and r['ticker'] not in first: first[r['ticker']] = (r, p)
v = list(first.values()); k = sum(r['y'] for r, _ in v)
out['prop_v2_ge_089_ask_le_090'] = dict(n=len(v), hit=round(k/len(v), 3) if v else None, wilson95=wilson(k, len(v)), mean_p=round(sum(p for _, p in v)/len(v), 3) if v else None, mean_ask=round(sum(r['ask'] for r, _ in v)/len(v), 3) if v else None,
    roi_at_ask=round(sum(r['y']/r['ask']-1 for r, _ in v)/len(v), 3) if v else None)
json.dump(out, open(os.path.join(ROOT, 'research/model_v2/extra_diag_2026-10-21.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
