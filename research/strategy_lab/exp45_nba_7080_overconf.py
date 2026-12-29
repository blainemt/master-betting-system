#!/usr/bin/env python3
"""Exp 45: 70-85% NBA/NHL player-prop legs vs real Kalshi asks (over-confidence check). PAPER / READ-ONLY, no network.
Reuses the Exp 43 graded machinery and cache (exp43_cache/snapshots.json + mk_*.json): settled Nov 6-30 2026 NBA/NHL prop markets,
snapshot = hourly candle ending in [S-3h, S-2h] (S = ESPN start), open before S-2h, valid 0<bid<=ask<1; YES a=yes_ask, NO a=1-yes_bid.
Markets not finalized when Exp 43 fetched (~20:30 PT Nov 30, i.e. most Nov 30 games incl. LAL@HOU) are NOT in the set.

PREREG (declared before computing; ONE look):
 Bands: [.70,.75) and [.75,.80) primary, [.80,.85) context. r = (y - a - 0.07a(1-a))*100 pts, y = settlement value.
 Cells: band; league x band; series x band; side (YES/NO) x band; NBA YES-only x band (the ticket population). Game-cluster bootstrap
 B=2000 seed 45, 95% CI and one-sided 90% LCB (10th pct); IDEA-56 date_min/max/n_days/n_games per cell. "Over-confident" (market too high)
 is SUPPORTED for a cell only if the 95% CI upper < 0; "reported positive" only if LCB90 > 0 and n_days >= 14 (report-only either way).
 Correlation (OBSERVATION ONLY): NBA YES sides in [.70,.85), de-duplicated to ONE rung per (game, player, series) (the rung with ask
 closest to .775). Per game: misses M_g. Null: independent Bernoulli with p_i = a_i shifted by the pooled observed (hit - ask) so the null has
 the right mean; 2000 sims. Report dispersion ratio sum_g (M_g - E_g)^2 / sum_g Var_g (observed, and the null 5-95% range) and P(>=3 misses
 in a game | >=4 legs) observed vs null. Also the same for (game, team) via the player's team code prefix.
"""
import os, json, numpy as np, pandas as pd
import exp43_idea59_highask as E
H = os.path.dirname(os.path.abspath(__file__)); C = E.C
def rows():
    sn = json.load(open(os.path.join(C, 'snapshots.json'))); mk = {}
    for lg, ss in E.SERIES.items():
        for s in ss:
            for m in E.markets(s): mk[m['ticker']] = (lg, s, m)
    out = []
    for t, v in sn['snaps'].items():
        lg, s, m = mk[t]; c = v['c']
        if not (v['T'] - 3600 <= c['ts'] <= v['T']) or c['bid'] is None or c['ask'] is None: continue
        bid, ask = float(c['bid']), float(c['ask'])
        if not (0 < bid <= ask < 1): continue
        res = m.get('result'); sv = m.get('settlement_value_dollars'); yv = 1.0 if res == 'yes' else 0.0 if res == 'no' else (float(sv) if sv is not None else None)
        if yv is None: continue
        d, _ = E.ev_date(m['event_ticker']); seg = t.split('-')
        for side, a, y in (('yes', ask, yv), ('no', round(1 - bid, 4), 1 - yv)):
            if 0.70 <= a < 0.85:
                out.append(dict(lg=lg, series=s, ticker=t, player=seg[2] if len(seg) > 3 else '', side=side, a=a, y=y, binary=res in ('yes', 'no'), day=str(d),
                                gm=lg + ':' + m['event_ticker'].split('-')[1], r=(y - a - 0.07 * a * (1 - a)) * 100, raw=(y - a) * 100))
    D = pd.DataFrame(out); D['band'] = pd.cut(D.a, [0.6999, .75 - 1e-9, .80 - 1e-9, .85 - 1e-9], labels=['0.70-0.75', '0.75-0.80', '0.80-0.85']).astype(str)
    return D
def cell(x):
    if len(x) == 0: return dict(n=0)
    g = x.groupby('gm').r.agg(['sum', 'count']); S, N = g['sum'].values, g['count'].values; rng = np.random.default_rng(45)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)]); dd = pd.to_datetime(x.day); nd = int(dd.dt.date.nunique())
    return dict(n=len(x), n_games=int(x.gm.nunique()), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), raw_pts=round(float(x.raw.mean()), 2),
                fee_adj_pts=round(float(x.r.mean()), 2), ci95=[round(float(o[50]), 2), round(float(o[1949]), 2)], lcb90=round(float(o[200]), 2),
                date_min=str(dd.min().date()), date_max=str(dd.max().date()), n_days=nd, flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok',
                overconfident_supported=bool(o[1949] < 0 and nd >= 14), reported_positive=bool(o[200] > 0 and nd >= 14))
def clustering(D, key):
    x = D[(D.lg == 'nba') & (D.side == 'yes') & D.binary].copy(); x['dist'] = (x.a - .775).abs()
    x = x.sort_values('dist').drop_duplicates(['gm', 'player', 'series']); x['grp'] = x.gm if key == 'game' else x.gm + ':' + x.player.str[:3]
    shift = x.y.mean() - x.a.mean(); p = (x.a + shift).clip(0.01, 0.99).values; miss = 1 - x.y.values; grp = x.grp.values
    codes, inv = np.unique(grp, return_inverse=True); n = np.bincount(inv)
    def stats(m):
        M = np.bincount(inv, weights=m); Eg = np.bincount(inv, weights=1 - p); V = np.bincount(inv, weights=p * (1 - p))
        big = n >= 4; return float(((M - Eg) ** 2).sum() / V.sum()), float((M[big] >= 3).mean()) if big.any() else float('nan')
    obs = stats(miss); rng = np.random.default_rng(45); sims = np.array([stats((rng.random(len(p)) > p).astype(float)) for _ in range(2000)])
    return dict(unit=key, n_legs=len(x), n_groups=len(codes), groups_with_4plus=int((n >= 4).sum()), dispersion_obs=round(obs[0], 3),
                dispersion_null_5_95=[round(float(np.percentile(sims[:, 0], 5)), 3), round(float(np.percentile(sims[:, 0], 95)), 3)],
                p_dispersion_ge_obs=round(float((sims[:, 0] >= obs[0]).mean()), 4), p3miss_given4_obs=round(obs[1], 4),
                p3miss_given4_null_5_95=[round(float(np.nanpercentile(sims[:, 1], 5)), 4), round(float(np.nanpercentile(sims[:, 1], 95)), 4)])
if __name__ == '__main__':
    D = rows(); bands = ['0.70-0.75', '0.75-0.80', '0.80-0.85']
    OUT = dict(n_sides=len(D), ALL=cell(D), by_band={b: cell(D[D.band == b]) for b in bands},
               league_band={f'{l}|{b}': cell(D[(D.lg == l) & (D.band == b)]) for l in ('nba', 'nhl') for b in bands},
               side_band={f'{s}|{b}': cell(D[(D.side == s) & (D.band == b)]) for s in ('yes', 'no') for b in bands},
               nba_yes_band={b: cell(D[(D.lg == 'nba') & (D.side == 'yes') & (D.band == b)]) for b in bands},
               series_band={f'{s}|{b}': cell(D[(D.series == s) & (D.band == b)]) for s in sorted(D.series.unique()) for b in bands},
               series_yes_7080={s: cell(D[(D.series == s) & (D.side == 'yes') & (D.a < .80)]) for s in sorted(D.series.unique())},
               clustering_game=clustering(D, 'game'), clustering_team=clustering(D, 'team'),
               lal_hou_nov30_present=bool(D.gm.str.contains('26NOV30LALHOU').any()))
    json.dump(OUT, open(os.path.join(H, 'exp45_nba_7080_results.json'), 'w'), indent=1); print(json.dumps(OUT, indent=1))
