#!/usr/bin/env python3
"""Exp 55 = scout-2026-11-30-97 (CBB heavy favorites: Win-but-Did-Not-Cover, WDNC) on Kalshi. PAPER / READ-ONLY, no network.
Source (read-only): research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet. Price-only test (no model, nothing fitted).

PREREG (declared before computing; ONE look):
 Universe: tier 'live', KXNCAAMBGAME + KXNCAAMBSPREAD, horizon 'last', result in {yes,no}, valid quote 0<bid<=ask<1,
   scheduled start PT 2026-11-01..11-27 (Nov 28-30 excluded).
 Favourite = GAME side with higher mid. Main rung = favourite-side SPREAD rung ("<fav> wins by over S") with mid closest to 0.50.
 Heavy: main strike S >= 11.5 (primary, i.e. spread >= 12); sensitivity S >= 14.5 and S >= 19.5.
 WDNC = favourite GAME settles yes AND main rung settles no. Implied P(WDNC) = mid_ML(fav) - mid_rung (cover implies win for S>0).
 Metrics: (a) price-free: realized WDNC - implied, pts. (b) Package = buy fav ML YES at ask + buy rung NO at (1 - rung bid); payoff
   1 + 1{WDNC}; r = (1 + WDNC - aML - aNO - fee(aML) - fee(aNO)) * 100, fee = ceil(7a(1-a)) c. (c) legs alone: dog-ATS (rung NO) and
   fav ML YES at ask+fee. Game-cluster bootstrap B=2000 seed 97, 95%/90% CI. Chronological split: early 11-01..11-14, late 11-15..11-27.
 Kill (per scout): WDNC not above implied (95% CI includes or below 0), OR package r 90% CI upper <= 0. Promising only if both halves
   same sign AND full-window 95% CI > 0 on package r AND n_days >= 14.
 FORWARD LOOK (frozen, not run): same rule on starts after a new custody date once n_days >= 14 and n_games >= 150 heavy games.
"""
import os, json, math, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
d = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
d = d[d.series.isin(['KXNCAAMBGAME', 'KXNCAAMBSPREAD']) & (d.tier == 'live') & (d.horizon == 'last') & d.result.isin(['yes', 'no'])].copy()
d['ptday'] = pd.to_datetime(d.scheduled_start_utc, utc=True).dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
d = d[(d.ptday >= '2026-11-01') & (d.ptday <= '2026-11-27') & (d.yes_bid > 0) & (d.yes_bid <= d.yes_ask) & (d.yes_ask < 1)]
d['mid'] = (d.yes_bid + d.yes_ask) / 2
fee = lambda a: math.ceil(round(7 * a * (1 - a), 6)) / 100
G = d[d.series == 'KXNCAAMBGAME']; S = d[d.series == 'KXNCAAMBSPREAD']
rows = []; skipped = dict(no_two_sided_game=0, no_fav_rungs=0)
for gid, g in G.groupby('game_id'):
    if len(g) != 2: skipped['no_two_sided_game'] += 1; continue
    f = g.sort_values('mid').iloc[-1]; team = f.yes_sub_title.strip()
    s = S[(S.game_id == gid) & S.yes_sub_title.str.startswith(team + ' wins by over')]
    if s.empty: skipped['no_fav_rungs'] += 1; continue
    m = s.iloc[(s.mid - 0.5).abs().argsort()].iloc[0]
    win = f.result == 'yes'; cover = m.result == 'yes'
    if cover and not win: continue  # impossible; guards bad rows
    aML = float(f.yes_ask); aNO = round(1 - float(m.yes_bid), 4)
    w = 1.0 if (win and not cover) else 0.0
    rows.append(dict(gm=gid, day=f.ptday, strike=float(m.floor_strike), mid_ml=float(f.mid), mid_rung=float(m.mid), rung_vol=float(m.volume),
                     implied=float(f.mid - m.mid), wdnc=w, resid=(w - float(f.mid - m.mid)) * 100,
                     r_pkg=(1 + w - aML - aNO - fee(aML) - fee(aNO)) * 100,
                     r_dog=((0.0 if cover else 1.0) - aNO - fee(aNO)) * 100, r_fav=((1.0 if win else 0.0) - aML - fee(aML)) * 100,
                     pkg_cost=aML + aNO - 1))
X = pd.DataFrame(rows)
def boot(x, col, seed=97):
    v = x[col].values; rng = np.random.default_rng(seed)  # one row per game -> game-cluster = row bootstrap
    o = np.sort([v[rng.integers(0, len(v), len(v))].mean() for _ in range(2000)])
    return dict(mean=round(float(v.mean()), 3), ci95=[round(float(o[50]), 3), round(float(o[1949]), 3)], ci90=[round(float(o[100]), 3), round(float(o[1899]), 3)])
def block(x):
    nd = int(x.day.nunique())
    return dict(date_min=x.day.min(), date_max=x.day.max(), n_days=nd, n_games=len(x), flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok',
                wdnc_rate=round(float(x.wdnc.mean()), 4), implied_mean=round(float(x.implied.mean()), 4), median_strike=float(x.strike.median()),
                median_pkg_cost_c=round(float(x.pkg_cost.median()) * 100, 1), share_rung_vol0=round(float((x.rung_vol <= 0).mean()), 3),
                resid_pts=boot(x, 'resid'), r_pkg=boot(x, 'r_pkg'), r_dog_ats=boot(x, 'r_dog'), r_fav_ml=boot(x, 'r_fav'))
OUT = dict(skipped=skipped, n_games_all=len(X), all_games_resid=boot(X, 'resid') if len(X) else None)
for thr in (11.5, 14.5, 19.5):
    x = X[X.strike >= thr]
    OUT[f'S>={thr}'] = dict(full=block(x), early=block(x[x.day <= '2026-11-14']), late=block(x[x.day >= '2026-11-15']))
p = OUT['S>=11.5']
kill = p['full']['resid_pts']['ci95'][0] <= 0 or p['full']['r_pkg']['ci90'][1] <= 0
prom = (not kill) and p['full']['r_pkg']['ci95'][0] > 0 and p['full']['n_days'] >= 14 and np.sign(p['early']['r_pkg']['mean']) == np.sign(p['late']['r_pkg']['mean'])
OUT['verdict'] = 'KILLED' if kill else ('PROMISING (lead, forward look needed)' if prom else 'INCONCLUSIVE')
json.dump(OUT, open(os.path.join(H, 'exp55_scout97_results.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
