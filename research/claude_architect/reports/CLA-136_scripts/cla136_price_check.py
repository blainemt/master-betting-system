#!/usr/bin/env python3
"""CLA-136 price check: does the Kalshi Week 16 rushing ladder (snapshot 2026-12-26 18:20 UTC, CLA-108 extract)
already price a back's stuff rate? Model-free: ratio of the rung priced near 75c to the rung priced near 45c
('floor depth'), correlated with the back's season-to-date stuff rate and line yards. No outcomes used."""
import re
import numpy as np
import pandas as pd

ROOT = '/workspace/master-betting/'
OUT = ROOT + 'research/claude_architect/reports/CLA-136_scripts/'
kx = pd.read_json(ROOT + 'research/claude_architect/reports/CLA-108_scripts/kx16.jsonl', lines=True)
kx['code'] = kx.tk.str.split('-').str[2]
kx['rung'] = kx.tk.str.split('-').str[3].astype(float)
kx['mid'] = (kx.yb + kx.ya) / 2
kx['wid'] = kx.ya - kx.yb


def k_at(g, q):
    g = g.sort_values('rung')
    r, m = g.rung.values, g.mid.values
    for i in range(len(r) - 1):
        if m[i] >= q >= m[i + 1] and m[i] > m[i + 1]:
            return r[i] + (m[i] - q) / (m[i] - m[i + 1]) * (r[i + 1] - r[i])
    return np.nan


rows = []
for code, g in kx.groupby('code'):
    g2 = g[g.wid <= 0.08]
    rows.append(dict(code=code, n_rungs=len(g), k75=k_at(g2, 0.75), k45=k_at(g2, 0.45), top_mid=g.mid.max(), low_rung=g.rung.min()))
lad = pd.DataFrame(rows)
lad['depth'] = lad.k75 / lad.k45

pl = pd.read_csv(OUT + 'pl_pbp26.csv')
pan = pd.read_csv(OUT + 'panel.csv')
nm = pan[pan.s == 2026].sort_values('w').groupby('pid').tail(1)[['pid', 'nm', 'tm', 'vol4', 'md8']]
pl = pl.sort_values('w').groupby('pid').tail(1)
pl['car_td'] = pl.c_car + pl.g_car_pbp
pl['stuff_td'] = (pl.pl_stuff.fillna(0) * pl.c_car + pl.g_stuff) / pl.car_td
pl['ly_td'] = (pl.pl_ly.fillna(0) * pl.c_car + pl.g_ly) / pl.car_td
pl = pl[(pl.car_td >= 40) & pl.pl_stuff.notna()].merge(nm, on='pid')


def key(r):
    parts = re.sub(r'[^A-Za-z ]', '', r.nm).split()
    parts = [p for p in parts if p.upper() not in ('JR', 'SR', 'II', 'III', 'IV')]
    return (r.tm + parts[0][0] + ''.join(parts[1:])).upper()


pl['key'] = pl.apply(key, axis=1)
lad['key'] = lad.code.str.replace(r'\d+$', '', regex=True)
j = lad.merge(pl[['key', 'nm', 'stuff_td', 'ly_td', 'car_td', 'vol4', 'md8']], on='key', how='inner')
print('ladder players', len(lad), 'matched backs', len(j), 'with both rungs', int(j.depth.notna().sum()))
d = j.dropna(subset=['depth'])
print(d[['nm', 'k75', 'k45', 'depth', 'stuff_td', 'ly_td', 'car_td', 'vol4']].round(3).sort_values('stuff_td').to_string(index=False))
for a in ('stuff_td', 'ly_td', 'vol4'):
    print('spearman depth vs', a, round(d.depth.rank().corr(d[a].rank()), 3), 'pearson', round(np.corrcoef(d.depth, d[a])[0, 1], 3), 'n', len(d))
# partial: depth on stuff controlling for volume (bigger workloads have deeper floors)
X = np.c_[np.ones(len(d)), (d.stuff_td - d.stuff_td.mean()) / d.stuff_td.std(), (d.vol4 - d.vol4.mean()) / d.vol4.std()]
b = np.linalg.lstsq(X, d.depth.values, rcond=None)[0]
e = d.depth.values - X @ b
se = np.sqrt(np.diag(np.linalg.inv(X.T @ X) * (e @ e) / (len(d) - 3)))
print('OLS depth ~ stuff_z + vol4_z: coef', np.round(b, 4), 'se', np.round(se, 4), 't', np.round(b / se, 2))
d.to_csv(OUT + 'eval_price_check.csv', index=False)
