"""Exp 191 Part B (IDEA-249). Spec exp191_SPEC_exploratory.md (hash-locked before this ran)."""
import json, numpy as np, pandas as pd
SD = '/workspace/master-betting/research/strategy_lab'; B = 2000; SEED = 249
D = pd.read_pickle('/workspace/exp189_work/u1_D.pkl'); D = D[(D.blk == 'period') & D.binary & (D.side == 'no') & (D.a >= .65) & (D.a < .85)].copy()
D['r'] = (D.y - D.a - .07 * D.a * (1 - D.a)) * 100; D['gross'] = (D.y - D.a) * 100
def boot(x, col):
    g = x.groupby('gm'); S = g[col].sum().values; N = g[col].size().values; n = len(S)
    if n < 2: return None
    rng = np.random.default_rng(SEED); o = np.empty(B)
    for i in range(B): k = rng.integers(n, size=n); o[i] = S[k].sum() / N[k].sum()
    return [round(float(np.percentile(o, 2.5)), 3), round(float(np.percentile(o, 97.5)), 3)]
def summ(x):
    if len(x) == 0: return dict(n_legs=0)
    ci = boot(x, 'r')
    return dict(n_legs=int(len(x)), n_games=int(x.gm.nunique()), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4),
                gross_pp=round(float(x.gross.mean()), 3), r_pp=round(float(x.r.mean()), 3), r_CI95=ci, flag=('TOO SHORT (n_days<14)' if x.day.nunique() < 14 else 'ok') + ('; TOO THIN (CI width>10pp)' if ci and ci[1] - ci[0] > 10 else ''))
W = {'primary_Nov6_27': (D.day >= '2026-11-06') & (D.day <= '2026-11-27'), 'barred_Nov28_29': (D.day >= '2026-11-28') & (D.day <= '2026-11-29'), 'forward_Nov30_Dec3': D.day >= '2026-11-30'}
OUT = dict(spec_sha256=open(f'{SD}/exp191_SHA256_spec.txt').read().split()[0])
SIB = ['2Q_TOTAL', '3Q_TOTAL', '4Q_TOTAL', '1H_TOTAL']; NB = D[D.lg == 'nba']
OUT['reference_1Q_TOTAL'] = {k: summ(NB[(NB.fam == '1Q_TOTAL') & m]) for k, m in W.items()}
OUT['siblings'] = {f: {k: summ(NB[(NB.fam == f) & m]) for k, m in W.items()} for f in SIB}
pos = [f for f in SIB if OUT['siblings'][f]['primary_Nov6_27']['n_legs'] >= 100 and OUT['siblings'][f]['primary_Nov6_27']['r_pp'] > 0]
cil = [f for f in SIB if OUT['siblings'][f]['primary_Nov6_27'].get('r_CI95') and OUT['siblings'][f]['primary_Nov6_27']['r_CI95'][0] > 0]
OUT['pooled_siblings'] = {k: summ(NB[NB.fam.isin(SIB) & m]) for k, m in W.items()}
npos = len(pos); verdict = 'LIKELY GHOST' if npos <= 1 else ('INCONCLUSIVE' if npos == 2 else 'FAMILY PATTERN (not an edge claim)')
OUT['positive_siblings'] = pos; OUT['n_positive'] = npos; OUT['n_CI_lower_gt0'] = len(cil); OUT['verdict_246'] = verdict
OUT['V249a_NHL_1P_TOTAL_NO'] = {k: summ(D[(D.lg == 'nhl') & (D.fam == '1P_TOTAL') & m]) for k, m in W.items()}
# cross-check only: existing grid cells
try:
    c = pd.read_csv(f'{SD}/leg_selection_grid_cells.csv'); c = c[(c.league == 'nba') & c.fam.isin(SIB + ['1Q_TOTAL']) & (c.side == 'no')]
    OUT['grid_cells_crosscheck'] = c[['cell', 'status', 'fam', 'primary_n', 'primary_n_days', 'primary_hit', 'primary_ask', 'primary_r']].to_dict('records')
except Exception as e: OUT['grid_cells_crosscheck'] = str(e)
json.dump(OUT, open(f'{SD}/exp191_partB_results.json', 'w'), indent=1, default=str)
for f in ['1Q_TOTAL'] + SIB:
    s = (OUT['reference_1Q_TOTAL'] if f == '1Q_TOTAL' else OUT['siblings'][f])
    for k, v in s.items(): print(f, k, v)
for k, v in OUT['pooled_siblings'].items(): print('POOLED', k, v)
print('positive', pos, 'n_pos', npos, 'CI>0', cil, 'VERDICT', verdict)
for k, v in OUT['V249a_NHL_1P_TOTAL_NO'].items(): print('NHL1P', k, v)
print(json.dumps(OUT['grid_cells_crosscheck'])[:1800])
