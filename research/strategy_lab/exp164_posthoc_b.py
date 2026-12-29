"""Exp 164 POST-HOC (not in prereg, uncounted): leverage check on the quote regression. Reads exp164_nhl_game_factor_results.json."""
import json, numpy as np, pandas as pd
o = json.load(open('/workspace/master-betting/research/strategy_lab/exp164_nhl_game_factor_results.json'))
D = pd.DataFrame(o['b']['heavy_tickets']); D['y'] = np.log(D.r); B = 4000
def fit(x): return np.linalg.lstsq(np.column_stack([np.ones(len(x)), x.n, x.logU]), x.y, rcond=None)[0]
res = {}
for name, x in {'all_heavy': D, 'n_le_45 (drop T5,T400,T800)': D[D.n <= 45], 'n_le_45 & m1<=10': D[(D.n <= 45) & (D.m1 <= 10)]}.items():
    b = fit(x); rng = np.random.default_rng(164); bs = [fit(x.iloc[rng.integers(0, len(x), len(x))])[2] for _ in range(B)]
    res[name] = dict(n=len(x), nights=int(x.night.nunique()), b_nlegs=round(float(b[1]), 4), b2=round(float(b[2]), 3), ci=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)], corr_logU_n=round(float(np.corrcoef(x.logU, x.n)[0, 1]), 3))
m = D[(D.n >= 24) & (D.n <= 30)][['tag', 'n', 'm1', 'p', 'PI', 'r', 'logU']].round(4)
res['n24_30_by_m1'] = m.sort_values('m1').to_dict('records')
json.dump(res, open('/workspace/master-betting/research/strategy_lab/exp164_posthoc_b_results.json', 'w'), indent=1); print(json.dumps(res, indent=0)[:2500])
