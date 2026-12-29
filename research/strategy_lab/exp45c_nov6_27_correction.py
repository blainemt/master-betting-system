#!/usr/bin/env python3
"""Exp 45c: CORRECTION of Exp 45 / Exp 43 to the legal window Nov 6-27 2026 (Nov 28-29 barred; Nov 30 excluded too). PAPER / READ-ONLY, no network.
Trigger: Model Researcher (research/quant_models_2026-11-30/REPORT.md) noted Exp 45's 1.465x same-game miss dispersion used the Exp 43 cache
through Nov 30, which includes the barred Nov 28-29 window. This file does NOT rewrite Exp 45/43; it recomputes the same declared quantities
with event date (from event ticker) <= 2026-11-27, using the Exp 45 code unchanged (rows(), cell(), clustering()) and the Exp 43 band rule.
Same one-rung rule as Exp 45: NBA YES, binary, ask in [.70,.85), one rung per (game, player, series) closest to .775; null = independent
Bernoulli with pooled mean shift, 2000 sims, seed 45. Splits mirror MR's: train day 11-06..11-21, eval 11-22..11-27, pooled 11-06..11-27.
No rule is picked from these numbers; they replace the superseded 1.465 and the Nov 6-30 band cells.
"""
import os, json, numpy as np, pandas as pd
import exp43_idea59_highask as E
import exp45_nba_7080_overconf as X
H = os.path.dirname(os.path.abspath(__file__)); C = E.C
D = X.rows(); D = D[D.day <= '2026-11-27']
bands = ['0.70-0.75', '0.75-0.80', '0.80-0.85']
OUT = dict(note='Supersedes Exp 45 dispersion 1.465 (window Nov 6-30, included barred Nov 28-29) and Exp 45/43 Nov 6-30 cells.',
           window=dict(date_min=D.day.min(), date_max=D.day.max(), n_days=int(D.day.nunique())),
           exp45_ALL=X.cell(D), exp45_by_band={b: X.cell(D[D.band == b]) for b in bands},
           exp45_nba_yes_band={b: X.cell(D[(D.lg == 'nba') & (D.side == 'yes') & (D.band == b)]) for b in bands},
           exp45_series_band={f'{s}|{b}': X.cell(D[(D.series == s) & (D.band == b)]) for s in ('KXNBAREB', 'KXNBASTL', 'KXNBABLK') for b in bands},
           exp45_series_yes_7080={s: X.cell(D[(D.series == s) & (D.side == 'yes') & (D.a < .80)]) for s in ('KXNBAREB', 'KXNBASTL', 'KXNBABLK')},
           dispersion={k: dict(game=X.clustering(d, 'game'), team=X.clustering(d, 'team')) for k, d in
                       (('pooled_1106_1127', D), ('train_1106_1121', D[D.day <= '2026-11-21']), ('eval_1122_1127', D[D.day >= '2026-11-22']))})
# Exp 43 (0.90-0.99) recomputed with its own rule, day <= 11-27
sn = json.load(open(os.path.join(C, 'snapshots.json'))); mk = {}
for lg, ss in E.SERIES.items():
    for s in ss:
        for m in E.markets(s): mk[m['ticker']] = (lg, s, m)
rows = []
for t, v in sn['snaps'].items():
    lg, s, m = mk[t]; c = v['c']
    if not (v['T'] - 3600 <= c['ts'] <= v['T']) or c['bid'] is None or c['ask'] is None: continue
    bid, ask = float(c['bid']), float(c['ask'])
    if not (0 < bid <= ask < 1): continue
    res = m.get('result'); sv = float(m['settlement_value_dollars']) if m.get('settlement_value_dollars') is not None else None
    yv = 1.0 if res == 'yes' else 0.0 if res == 'no' else sv
    if yv is None: continue
    d, _ = E.ev_date(m['event_ticker'])
    if str(d) > '2026-11-27': continue
    for side, a, y in (('yes', ask, yv), ('no', round(1 - bid, 4), 1 - yv)):
        if 0.90 <= a <= 0.99:
            rows.append(dict(lg=lg, series=s, side=side, a=a, y=y, day=str(d), gm=lg + ':' + m['event_ticker'].split('-')[1], r=(y - a - 0.07 * a * (1 - a)) * 100, raw=(y - a) * 100))
G = pd.DataFrame(rows); G['band'] = pd.cut(G.a, [0.8999, 0.93 - 1e-9, 0.96 - 1e-9, 0.9901], labels=['0.90-0.93', '0.93-0.96', '0.96-0.99']).astype(str)
def cell59(x):
    g = x.groupby('gm').r.agg(['sum', 'count']); S, N = g['sum'].values, g['count'].values; rng = np.random.default_rng(59)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)]); dd = pd.to_datetime(x.day); nd = int(dd.dt.date.nunique())
    return dict(n=len(x), n_games=int(x.gm.nunique()), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), fee_adj_pts=round(float(x.r.mean()), 2),
                ci95=[round(float(o[50]), 2), round(float(o[1949]), 2)], lcb90=round(float(o[200]), 2), date_min=str(dd.min().date()), date_max=str(dd.max().date()), n_days=nd,
                reported_positive=bool(o[200] > 0 and nd >= 14))
OUT['exp43_ALL'] = cell59(G); OUT['exp43_by_band'] = {b: cell59(G[G.band == b]) for b in ['0.90-0.93', '0.93-0.96', '0.96-0.99']}
OUT['exp43_by_league'] = {l: cell59(G[G.lg == l]) for l in ('nba', 'nhl')}
json.dump(OUT, open(os.path.join(H, 'exp45c_nov6_27_correction.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
# Diagnostic vs MR (added after first run of the above; reconciles samples, picks nothing): MR used k_legs (paper-trial candidate tickers,
# build-time ask). Restrict this cache to (a) games present in k_legs, (b) tickers present in k_legs.
k = pd.read_parquet(os.path.join(H, '../mass_search/data/k_legs.parquet'), filters=[('day', '>=', '2026-11-06'), ('day', '<=', '2026-11-27')]); k = k[k.league == 'nba']
kg = set(k.ticker.str.split('-').str[1]); kt = set(k.ticker); D['seg'] = D.gm.str.split(':').str[1]; OUT['mr_reconcile'] = {}
for nm, sel in (('train', D.day <= '2026-11-21'), ('eval', D.day >= '2026-11-22'), ('pooled', D.day.notna())):
    OUT['mr_reconcile'][nm] = dict(k_legs_games=X.clustering(D[sel & D.seg.isin(kg)], 'game'), k_legs_tickers=X.clustering(D[sel & D.ticker.isin(kt)], 'game'))
OUT['mr_reported'] = dict(train=1.0363, eval=1.4782, pooled=1.179, source='research/quant_models_2026-11-30/results/joint_copula.json')
json.dump(OUT, open(os.path.join(H, 'exp45c_nov6_27_correction.json'), 'w'), indent=1, default=str)
