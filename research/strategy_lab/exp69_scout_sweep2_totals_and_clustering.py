#!/usr/bin/env python3
"""Exp 69: independent checks of Kalshi Market Scout sweep 2 (research/market_scout/sweep2_leggrade_findings_2026-12-01.md). PAPER / READ-ONLY, no network.
(A) Finding 4 (full-game TOTALS legs at ask 0.85-0.93: +6.6 pp, ROI +6.5% after fee, n = 62) recomputed with MY code from the Scout's saved leg file
    /workspace/scratch/market_scout_2026-12-01/sweep2_legs.json (their fetched legs + asks; my parsing, dedup, fee, clustering).
    Unit: unique (leg ticker, side) priced and binary-settled; ask in [0.85, 0.93); series ends with 'TOTAL' and is not TEAMTOTAL / 1H / 2H.
    r = (y - a - 0.07a(1-a))*100. Game = ticker segment 2. CI: game-clustered bootstrap B 2000 seed 69. Barred Nov 28-29 (event date) separate.
(B) INDEPENDENT universe (not our selections): research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet, series KXNCAAFTOTAL and
    KXNCAAMBTOTAL, horizon 'last' (last pregame candle), valid 0 < bid <= ask < 1, volume > 0; YES a = yes_ask, NO a = 1 - yes_bid; side in set iff
    0.85 <= a < 0.93; y from result. Same r and CI. Event dates 2026-11-28/29 shown separately.
(C) Finding 7 (misses did not cluster within games on 40+ leg tickets: 19 games with >= 2 misses vs 24.9 expected): recount on the 40+ leg combos in
    the same leg file. Expected = sum over games of P(>= 2 misses) with independent legs at p = ask (Poisson-binomial). Game key = ticker segment 2
    (all markets of one game together); sensitivity: key = event ticker. Also the Exp 45/59 dispersion statistic D = sum (M_g - E_g)^2 / sum V_g on
    the same rows, mean-shifted p, 2000 independent sims (seed 69).
Declared before computing. The totals cell was selected by the Scout after scanning ~30 cells, so nothing here can promote it; only a forward test can.
"""
import os, json, collections, datetime as dt
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
MON = dict(SEP='09', OCT='10', NOV='11', DEC='12')
def edate(t):
    import re; m = re.search(r'26(SEP|OCT|NOV|DEC)(\d\d)', t.split('-')[1] if t.count('-') else '')
    return f'2026-{MON[m.group(1)]}-{m.group(2)}' if m else None
def fulltotal(t):
    s = t.split('-')[0]; return s.endswith('TOTAL') and not any(k in s for k in ('TEAMTOTAL', '1H', '2H', '1Q', 'P1'))
def boot(x, col='r', seed=69):
    g = x.groupby('game')[col].agg(['sum', 'size']); rng = np.random.default_rng(seed); k = rng.integers(0, len(g), (2000, len(g)))
    v = g['sum'].values[k].sum(1) / g['size'].values[k].sum(1); return [round(float(q), 2) for q in np.percentile(v, [2.5, 97.5])]
def cell(x):
    if not len(x): return dict(n=0)
    return dict(n=len(x), games=int(x.game.nunique()), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(), hit=round(float(x.y.mean()), 4),
                mean_ask=round(float(x.a.mean()), 4), hit_minus_ask_pp=round(float((x.y - x.a).mean() * 100), 2), r_after_fee=round(float(x.r.mean()), 2), ci=boot(x),
                roi_after_fee_pct=round(float(x.r.sum() / (x.a + 0.07 * x.a * (1 - x.a)).sum()), 2))
S = json.load(open('/workspace/scratch/market_scout_2026-12-01/sweep2_legs.json'))
rows = []
for c in S:
    for l in c.get('legs', []):
        rows.append(dict(combo=c['combo'], nlegs=len(c['legs']), leg=l['leg'], event=l.get('event'), side=l.get('side'), result=l.get('result'), a=l.get('ask')))
L = pd.DataFrame(rows); L['game'] = L.leg.map(lambda t: t.split('-')[1] if t.count('-') else t); L['day'] = L.leg.map(edate)
L['bin'] = L.result.isin(['yes', 'no']); L['y'] = (L.result == L.side).astype(float)
U = L[L.bin & L.a.notna() & (L.a > 0) & (L.a < 1)].drop_duplicates(['leg', 'side']).copy(); U['r'] = (U.y - U.a - 0.07 * U.a * (1 - U.a)) * 100
A = U[U.leg.map(fulltotal) & (U.a >= .85) & (U.a < .93)]
OUT = dict(A_scout_sample=dict(all=cell(A), excl_barred=cell(A[~A.day.isin(['2026-11-28', '2026-11-29'])]), barred=cell(A[A.day.isin(['2026-11-28', '2026-11-29'])]),
                               by_series={s: cell(g) for s, g in A.groupby(A.leg.map(lambda t: t.split('-')[0]))}))
P = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
P = P[P.series.isin(['KXNCAAFTOTAL', 'KXNCAAMBTOTAL']) & (P.horizon == 'last') & P.result.isin(['yes', 'no']) & (P.yes_bid > 0) & (P.yes_ask < 1) & (P.yes_bid <= P.yes_ask) & (P.volume > 0)]
B = pd.concat([P.assign(side='yes', a=P.yes_ask, y=(P.result == 'yes').astype(float)), P.assign(side='no', a=1 - P.yes_bid, y=(P.result == 'no').astype(float))])
B = B[(B.a >= .85) & (B.a < .93)].copy(); B['game'] = B.event_ticker.map(lambda t: t.split('-')[1]); B['day'] = pd.to_datetime(B.scheduled_start_utc).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
B['r'] = (B.y - B.a - 0.07 * B.a * (1 - B.a)) * 100
bar = B.day.isin(['2026-11-28', '2026-11-29'])
OUT['B_broad_ncaa_totals_last'] = dict(excl_barred=cell(B[~bar]), barred=cell(B[bar]), by_series={s: cell(g[~bar.loc[g.index]]) for s, g in B.groupby('series')},
                                       by_side={s: cell(g[~bar.loc[g.index]]) for s, g in B.groupby('side')})
# (C) clustering on 40+ leg tickets
X = L[(L.nlegs >= 40) & L.bin & L.a.notna() & (L.a > 0) & (L.a < 1)].copy(); X['miss'] = 1 - X.y
def pb_ge2(ps):
    q = np.array(ps); p0 = np.prod(q); p1 = sum((1 - q[i]) * np.prod(np.delete(q, i)) for i in range(len(q))); return 1 - p0 - p1
def clus(key):
    obs = ex = 0; ng = 0
    for (cb, g), d in X.groupby(['combo', key]):
        if len(d) < 2: continue
        ng += 1; obs += int(d.miss.sum() >= 2); ex += pb_ge2(d.a.values)
    return dict(multi_leg_games=ng, obs_ge2=obs, exp_ge2=round(float(ex), 2), ratio=round(obs / ex, 3))
# D on the same rows (per combo x game), p mean-shifted to the observed miss rate (Exp 45 convention)
def Dstat(key, seed=69):
    q = 1 - X.a.values; shift = X.miss.mean() - q.mean(); qs = np.clip(q + shift, 1e-4, 1 - 1e-4); X['_q'] = qs
    grp = X.groupby(['combo', key]); M = grp.miss.sum().values; E = grp._q.sum().values; V = grp._q.apply(lambda v: (v * (1 - v)).sum()).values
    Dv = ((M - E) ** 2).sum() / V.sum(); rng = np.random.default_rng(seed); idx = grp.indices; sims = []
    keys = list(idx.keys()); qv = X._q.values
    for _ in range(2000):
        m = np.array([(rng.random(len(idx[k])) < qv[idx[k]]).sum() for k in keys]); sims.append(((m - E) ** 2).sum() / V.sum())
    return dict(D=round(float(Dv), 3), null_5_95=[round(float(v), 3) for v in np.percentile(sims, [5, 95])], p=round(float(np.mean(np.array(sims) >= Dv)), 4), groups=len(keys), mean_shift=round(float(shift), 4))
OUT['C_40plus_clustering'] = dict(tickets=int(X.combo.nunique()), legs=len(X), misses=int(X.miss.sum()), expected_misses=round(float((1 - X.a).sum()), 1),
                                  window=[X.day.min(), X.day.max()], n_days=int(X.day.nunique()),
                                  game_key_segment2=clus('game'), event_key=clus('event'), D_game_segment2=Dstat('game'))
json.dump(OUT, open(os.path.join(H, 'exp69_scout_sweep2_results.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
