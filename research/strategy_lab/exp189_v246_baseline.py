"""Exp 189 Part B pre-freeze baseline (descriptive, NOT evidence; the frozen rule only counts legs from Dec 5). Spec exp189_SPEC_exploratory.md."""
import json, numpy as np, pandas as pd
SD = '/workspace/master-betting/research/strategy_lab'; B = 2000; SEED = 246
D = pd.read_pickle('/workspace/exp189_work/u1_D.pkl'); D = D[(D.lg == 'nba') & (D.fam == '1Q_TOTAL')]
OUT = dict(spec_sha256=open(f'{SD}/exp189_SHA256_spec.txt').read().split()[0], rows_1Q_total=int(len(D)), nonbinary=int((~D.binary).sum()))
D = D[D.binary & (D.a >= 0.65) & (D.a < 0.85)].copy(); D['r'] = (D.y - D.a - 0.07 * D.a * (1 - D.a)) * 100; D['gross'] = (D.y - D.a) * 100
def boot(x, col):
    g = x.groupby('gm'); S = g[col].sum().values; N = g[col].size().values; rng = np.random.default_rng(SEED); n = len(S)
    if n < 2: return None
    o = np.empty(B)
    for i in range(B): k = rng.integers(n, size=n); o[i] = S[k].sum() / N[k].sum()
    return [round(float(np.percentile(o, 2.5)), 3), round(float(np.percentile(o, 97.5)), 3)]
def summ(x):
    if len(x) == 0: return dict(n_legs=0)
    return dict(n_legs=int(len(x)), n_games=int(x.gm.nunique()), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), gross_pp=round(float(x.gross.mean()), 3), gross_CI95=boot(x, 'gross'), r_pp=round(float(x.r.mean()), 3), r_CI95=boot(x, 'r'), flag='TOO SHORT (n_days<14)' if x.day.nunique() < 14 else 'ok')
W = {'primary_Nov6_27': (D.day >= '2026-11-06') & (D.day <= '2026-11-27'), 'barred_Nov28_29': (D.day >= '2026-11-28') & (D.day <= '2026-11-29'), 'forward_Nov30_latest': D.day >= '2026-11-30', 'Dec1_latest': D.day >= '2026-12-01'}
for side in ('no', 'yes'):
    OUT[side] = {k: summ(D[(D.side == side) & m]) for k, m in W.items()}
# by day for the forward window (NO)
OUT['no_by_day_forward'] = {d: dict(n=int(len(g)), hit=round(float(g.y.mean()), 3), ask=round(float(g.a.mean()), 3), gross_pp=round(float(g.gross.mean()), 2)) for d, g in D[(D.side == 'no') & (D.day >= '2026-11-30')].groupby('day')}
OUT['no_primary_by_ask_band'] = {f'{lo}-{hi}': summ(D[(D.side == 'no') & W['primary_Nov6_27'] & (D.a >= lo) & (D.a < hi)]) for lo, hi in ((0.65, 0.75), (0.75, 0.85))}
json.dump(OUT, open(f'{SD}/exp189_v246_baseline_results.json', 'w'), indent=1, default=str)
for s in ('no', 'yes'):
    for k, v in OUT[s].items(): print(s, k, v)
print(OUT['no_by_day_forward']); print(OUT['no_primary_by_ask_band'])
