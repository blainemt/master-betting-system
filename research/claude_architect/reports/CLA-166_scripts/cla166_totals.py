#!/usr/bin/env python3
"""CLA-166 tail-total check: does the two-sided chase match add to the closing line on MLB tail totals?
Inputs: starts_feat_c.parquet (this folder, centred features) and CLA-121_scripts/feat.jsonl (clean closes 2023-2025)."""
import pandas as pd, numpy as np, json, warnings
warnings.filterwarnings('ignore')
from sklearn.linear_model import LogisticRegression
ROOT = '/workspace/master-betting/research/claude_architect/reports'
S = pd.read_parquet(ROOT + '/CLA-166_scripts/starts_feat_c.parquet')
F = pd.read_json(ROOT + '/CLA-121_scripts/feat.jsonl', lines=True)
F = F[['pk', 'y', 'd', 'tot', 'tl', 'tp']].dropna()
S['kk'] = S.f_pk + S.f_ok
g = S.groupby('game_pk').agg(n=('f_pch', 'size'), g_ch=('ch_sum', 'sum'), g_x=('f_x', 'sum'), g_k=('kk', 'sum'), g_p=('f_pch', 'sum'), g_o=('f_och', 'sum')).reset_index()
g = g[g.n == 2]
D = F.merge(g, left_on='pk', right_on='game_pk', how='inner')
D['whole'] = (D.tl == np.floor(D.tl)).astype(int)
D['date'] = D.d.astype(str)
D['diff'] = D.tot - D.tl
LEGS = {'ceil_NO_over_gap5.5': D['diff'] > 5.5, 'ceil_NO_over_gap7.5': D['diff'] > 7.5, 'floor_YES_over_gap4.5': D['diff'] < -4.5, 'floor_YES_over_gap5.5': D['diff'] < -5.5}
BASE = ['tl', 'tp', 'whole']
ARMS = {'M': BASE, 'M+chase': BASE + ['g_ch', 'g_x'], 'M+K': BASE + ['g_k'], 'M+K+chase': BASE + ['g_k', 'g_ch', 'g_x']}


def cl(dv, dates):
    dv = np.asarray(dv, dtype=float)
    gg = pd.DataFrame({'d': dv, 'k': dates}).groupby('k').d.agg(['sum', 'size'])
    N = len(dv)
    G = len(gg)
    mean = dv.sum() / N
    se = np.sqrt(G / (G - 1.0) * (((gg['sum'] - mean * gg['size']) ** 2).sum())) / N
    return float(mean), float(se)


OUT = {'n_games': int(len(D)), 'by_season': dict((str(k), int(v)) for k, v in D.groupby('y').size().items())}
for leg, yv in LEGS.items():
    D['ev'] = yv.astype(int)
    rows = []
    for test in (2024, 2025):
        tr = D[D.y < test]
        te = D[D.y == test].copy()
        cut = np.quantile(tr.g_ch, [1 / 3, 2 / 3])
        for a, f in ARMS.items():
            mu = tr[f].mean()
            sd = tr[f].std().replace(0, 1)
            m = LogisticRegression(C=50, max_iter=400).fit(((tr[f] - mu) / sd).values, tr.ev.values)
            te[a] = m.predict_proba(((te[f] - mu) / sd).values)[:, 1]
        te['tb'] = np.searchsorted(cut, te.g_ch.values)
        rows.append(te)
    T = pd.concat(rows)
    res = {'n': int(len(T)), 'event_rate': float(T.ev.mean()), 'leg_hit_rate': float(1 - T.ev.mean())}
    for a in ('M+chase', 'M+K', 'M+K+chase'):
        b = 'M' if a != 'M+K+chase' else 'M+K'
        m_, s_ = cl((T[a] - T.ev) ** 2 - (T[b] - T.ev) ** 2, T.date.values)
        res[a + '_vs_' + b] = dict(d_brier_e4=m_ * 1e4, se_e4=s_ * 1e4, z=m_ / s_)
    bk = []
    for b_, gg in T.groupby('tb'):
        m_, s_ = cl((1 - gg.ev) - (1 - gg['M']), gg.date.values)
        bk.append(dict(bin=int(b_), n=int(len(gg)), pred_hit=float(1 - gg['M'].mean()), hit=float(1 - gg.ev.mean()), resid=m_, se=s_, z=m_ / s_))
    res['chase_tercile_vs_market_model'] = bk
    OUT[leg] = res
    print(leg, 'n', res['n'], 'leg hit', round(res['leg_hit_rate'], 4), '|', ' | '.join('%s dB %.2f z %.2f' % (k, v['d_brier_e4'], v['z']) for k, v in res.items() if isinstance(v, dict)))
    print('   terciles of two-sided chase (low, mid, high):', ' | '.join('n%d pred %.3f hit %.3f resid %.3f z %.1f' % (b['n'], b['pred_hit'], b['hit'], b['resid'], b['z']) for b in bk))
json.dump(OUT, open(ROOT + '/CLA-166_scripts/results_totals.json', 'w'), indent=1)
print('games', OUT['n_games'], OUT['by_season'])
