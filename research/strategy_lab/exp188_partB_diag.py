"""Exp 188 Part B post-hoc diagnostics (Addendum 2). Reads /workspace/exp188_work/partB_matched.pkl written by exp188_partB_outlier.py."""
import pandas as pd, numpy as np, json
SD = '/workspace/master-betting/research/strategy_lab'
M = pd.read_pickle('/workspace/exp188_work/partB_matched.pkl'); P = M[(M.day >= '2026-11-06') & (M.day <= '2026-11-27')]
o = {}
o['diff_pctiles'] = {k: round(float(v), 2) for k, v in P['diff'].describe(percentiles=[.01, .05, .25, .5, .75, .95, .99]).items()}
o['abs_diff_ge10_n'] = int((P['diff'].abs() >= 10).sum()); o['abs_diff_ge10_share'] = round(float((P['diff'].abs() >= 10).mean()), 4)
d = P.assign(dec=pd.qcut(P.pc, 8, duplicates='drop')).groupby('dec', observed=True).agg(n=('y', 'size'), cons=('pc', 'mean'), hit=('y', 'mean'), ask=('a', 'mean')).round(4)
o['consensus_calibration_deciles'] = {str(k): v for k, v in d.to_dict('index').items()}
hi = P[P['diff'] >= 3]
o['ge3_by_family'] = {f'{a}|{b}': v for (a, b), v in hi.groupby(['lg', 'fam']).agg(n=('y', 'size'), hit=('y', 'mean'), ask=('a', 'mean'), cons=('pc', 'mean')).round(3).to_dict('index').items()}
o['ge3_by_side'] = {k: v for k, v in hi.groupby('side').agg(n=('y', 'size'), hit=('y', 'mean')).round(3).to_dict('index').items()}
o['ge3_nonbinary_rows'] = int((~hi.binary).sum()); o['ge3_binary_only'] = dict(n=int(hi.binary.sum()), hit=round(float(hi[hi.binary].y.mean()), 4), ask=round(float(hi[hi.binary].a.mean()), 4))
o['ge3_by_ask_band'] = {str(k): v for k, v in hi.assign(ab=pd.cut(hi.a, [0, .3, .5, .7, 1])).groupby('ab', observed=True).agg(n=('y', 'size'), hit=('y', 'mean'), ask=('a', 'mean'), cons=('pc', 'mean')).round(3).to_dict('index').items()}
o['ge3_hit_minus_cons_pp'] = round(float((hi.y - hi.pc).mean() * 100), 2); o['ge3_days'] = int(hi.day.nunique()); o['ge3_games'] = int(hi.gm.nunique())
o['mean_diff_all_pp'] = round(float(P['diff'].mean()), 3)
json.dump(o, open(f'{SD}/exp188_partB_diag_results.json', 'w'), indent=1, default=str); print(json.dumps(o)[:3000])
