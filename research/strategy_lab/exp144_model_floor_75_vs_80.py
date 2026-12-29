#!/usr/bin/env python3
"""Exp 144: calibrated-model-probability leg floor 75% vs 80% (70/85/90 for context).  PAPER / READ-ONLY / OFFLINE.  No RFQ, no order, no DB write.
Data: research/mass_search/data/k_legs.parquet (model-covered paper-trial legs; pregame-frozen model p, ask at freeze, settled win/loss; built by mass_search/build_data.py).
  * k_legs keeps only binary grades (win/loss): DNP / scalar legs are NOT in it.  Market Scout H14: a DNP leg settles 'scalar' at a fair price and the combo pays x that value
    (not void, not a loss).  So every number here is conditional on the player playing; DNP cost is outside this file (Exp 136: 3.9% of NO 3pm+pts legs settled scalar, r -7.09).
  * Saturated rows (model_p_raw >= .999 or <= .001) excluded; sensitivity uses model_p_raw on them.  Served model p is NaN for raw >= .95 or <= .05 (serve cap).
Probability measures:
  cal  = production calibrated p = engine.alt_ladder.cal_prob for YES legs (ask-anchored blend w*model + (1-w)*ask, w nba .13 / nhl .35 / nfl 0; model >= .95 or missing -> ask);
         NO legs use the served model p (exactly what dec02_hp/pool.py does).  w was chosen on paper-trial nights overlapping this window -> the cal measure is in-sample-ish.
  raw  = served model p (both sides).
Windows: EARLY Nov 6-16, LATE Nov 17-27 (holdout relative to early; nothing here was tuned), BARRED Nov 28-29 shown only, FORWARD Nov 30+: NONE in k_legs (no model-covered graded legs after Nov 29).
r = (y - a - 0.07 a (1-a)) * 100 per $1 leg.  Game-clustered bootstrap B=2000."""
import os, sys, math, json, zlib, collections, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, '..', '..')); sys.path.insert(0, ROOT)
from engine.alt_ladder import cal_prob, load_params
P = load_params(); B = 2000; HC = 0.9841
FLOORS = [.70, .75, .80, .85, .90]; NS = [15, 20, 30, 40, 60]
def win(d): return 'barred' if d in ('2026-11-28', '2026-11-29') else ('forward' if d >= '2026-11-30' else ('early' if d <= '2026-11-16' else 'late'))
def load(include_sat=False):
    K = pd.read_parquet(os.path.join(ROOT, 'research/mass_search/data/k_legs.parquet'))
    K['sat'] = (K.model_p_raw >= .999) | (K.model_p_raw <= .001)
    if not include_sat: K = K[~K.sat].copy()
    else: K = K.copy(); K.loc[K.sat, 'model_p'] = K.loc[K.sat, 'model_p_raw']
    K['a'] = K.ask; K['y'] = K.y.astype(float); K['r'] = (K.y - K.a - 0.07 * K.a * (1 - K.a)) * 100; K['win'] = K.day.map(win)
    mk = lambda f: 'PROP_x' if f.startswith('player_') else 'GAME'
    K['cal'] = [ (cal_prob(None if (m != m) else m, a, lg, mk(f), P) if s == 'yes' else m) for m, a, lg, f, s in zip(K.model_p, K.a, K.league, K.family, K.side)]
    K['raw'] = K.model_p
    K['pkey'] = np.where(K.player != '', K.player, K.ticker.str.rsplit('-', n=1).str[0])
    return K
def gstats(x, cid, col='r'):
    if len(x) == 0: return dict(n=0)
    g = x.groupby('game'); s = g[col].sum().values; n = g.size().values.astype(float)
    k = np.random.default_rng(zlib.crc32(cid.encode())).integers(0, len(s), (B, len(s))); v = s[k].sum(1) / n[k].sum(1)
    return dict(mean=float(s.sum() / n.sum()), ci=[float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))], p_le0=float((v <= 0).mean()), p_ge0=float((v >= 0).mean()))
def cell(x, cid, pcol):
    if len(x) < 30: return dict(n=len(x), note='n<30')
    days = sorted(x.day.unique()); x = x.assign(gap=(x.y - x[pcol]) * 100, gapa=(x.y - x.a) * 100)
    o = dict(n=len(x), n_games=int(x.game.nunique()), n_days=len(days), date_min=days[0], date_max=days[-1], TOO_SHORT=len(days) < 14, mean_p=float(x[pcol].mean()), mean_ask=float(x.a.mean()), hit=float(x.y.mean()))
    rr = gstats(x, cid + '|r'); gg = gstats(x, cid + '|g', 'gap'); o.update(r=rr['mean'], r_ci=rr['ci'], p_r_le0=rr['p_le0'], hit_minus_p=gg['mean'], hit_minus_p_ci=gg['ci'], hit_minus_ask=float(x.gapa.mean()))
    return o
GROUPS = [('ALL', lambda d: d), ('NBA yes', lambda d: d[(d.league == 'nba') & (d.side == 'yes')]), ('NBA no', lambda d: d[(d.league == 'nba') & (d.side == 'no')]),
          ('NHL yes', lambda d: d[(d.league == 'nhl') & (d.side == 'yes')]), ('NHL no', lambda d: d[(d.league == 'nhl') & (d.side == 'no')]),
          ('NFL yes', lambda d: d[(d.league == 'nfl') & (d.side == 'yes')]), ('NFL no', lambda d: d[(d.league == 'nfl') & (d.side == 'no')])]
def floor_table(K, tag=''):
    out = []
    for pcol in ('cal', 'raw'):
        for fl in FLOORS:
            for kind, sel in (('>=', lambda d: d[d[pcol] >= fl]), ('band', lambda d: d[(d[pcol] >= fl) & (d[pcol] < fl + .05)])):
                for gn, gf in GROUPS:
                    x = gf(sel(K)); cid = f'E144|{tag}{pcol}|{kind}{fl:.2f}|{gn}'
                    row = dict(cell=cid, measure=pcol, floor=fl, kind=kind, group=gn, primary=cell(x[x.win.isin(['early', 'late'])], cid + '|p', pcol))
                    for w in ('early', 'late', 'barred'):
                        xw = x[x.win == w]; row[w] = dict(n=len(xw), n_days=int(xw.day.nunique()), n_games=int(xw.game.nunique()), date_min=xw.day.min() if len(xw) else None, date_max=xw.day.max() if len(xw) else None,
                                                         hit=float(xw.y.mean()) if len(xw) else None, mean_p=float(xw[pcol].mean()) if len(xw) else None, mean_ask=float(xw.a.mean()) if len(xw) else None, r=float(xw.r.mean()) if len(xw) else None,
                                                         r_ci=gstats(xw, cid + '|' + w)['ci'] if len(xw) >= 30 else None)
                    out.append(row)
    return out
def esym(V, n):
    V = np.asarray(V); N = V.shape[1]; e = np.zeros((V.shape[0], n + 1)); e[:, 0] = 1.0
    for i in range(N): e[:, 1:] = e[:, 1:] + e[:, :-1] * V[:, i:i + 1]
    return e[:, n] / math.comb(N, n)
def builder_pool(d, pcol, fl):
    """builder rule: legs with p >= floor; NBA+NHL only; one leg per player per night (highest p; ties: higher ask, ticker)"""
    x = d[(d[pcol] >= fl) & d.league.isin(['nba', 'nhl'])].sort_values([pcol, 'a', 'ticker'], ascending=[False, False, True])
    return x.drop_duplicates(['day', 'pkey'])
def tickets(K, pcol, fl, gcap=2):
    X = K[K.win.isin(['early', 'late'])]; pool = builder_pool(X, pcol, fl); res = {}
    for n in NS:
        det = []; J = []; Pm = []; Pp = []; P2 = []
        for d, g in pool.groupby('day'):
            # deterministic builder ticket: top-n by p, <= gcap legs per game
            sel = g.groupby('game').head(gcap).head(n)
            if len(sel) == n:
                Pa = float(sel.a.prod()); det.append(dict(day=d, J=float(sel.y.prod()), Pm=float(sel[pcol].prod()), P=Pa, fee=0.07 * Pa * (1 - Pa), misses=int((1 - sel.y).sum()), exp_miss=float((1 - sel[pcol]).sum())))
            if len(g) >= n:
                v = esym([g.y.values, g[pcol].values, g.a.values, g.a.values ** 2], n); J.append(v[0]); Pm.append(v[1]); Pp.append(v[2]); P2.append(v[3])
        o = dict(pool_nights=int(pool.day.nunique()), pool_legs_per_night=float(pool.groupby('day').size().median()) if len(pool) else 0)
        if det:
            D = pd.DataFrame(det); cost = (D.P + D.fee).sum()
            o['builder'] = dict(nights=len(D), wins=int(D.J.sum()), model_allhit_mean=float(D.Pm.mean()), ask_product_mean=float(D.P.mean()), expected_wins_model=float(D.Pm.sum()), expected_wins_ask=float(D.P.sum()),
                                ev_realised=float(D.J.sum() / cost - 1), ev_model=float(D.Pm.sum() / cost - 1), ev_haircut=float((D.P * HC ** n).sum() / cost - 1), mean_misses=float(D.misses.mean()), mean_exp_miss_model=float(D.exp_miss.mean()),
                                misses_dist=dict(collections.Counter(D.misses.clip(upper=8).astype(int).tolist())))
        if len(J) >= 3:
            J, Pm, Pp, P2 = map(np.array, (J, Pm, Pp, P2)); fee = .07 * (Pp.mean() - P2.mean()); den = Pp.mean() + fee
            k = np.random.default_rng(zlib.crc32(f'E144|tk|{pcol}|{fl}|{n}'.encode())).integers(0, len(J), (B, len(J))); evb = (J[k].mean(1)) / (Pp[k].mean(1) + .07 * (Pp[k].mean(1) - P2[k].mean(1))) - 1
            o['all_subsets'] = dict(nights=len(J), all_hit_realised=float(J.mean()), all_hit_model=float(Pm.mean()), ask_product=float(Pp.mean()), realised_over_ask=float(J.mean() / Pp.mean()), realised_over_model=float(J.mean() / Pm.mean()),
                                    ev_realised=float(J.mean() / den - 1), ev_ci=[float(np.percentile(evb, 2.5)), float(np.percentile(evb, 97.5))], ev_model=float(Pm.mean() / den - 1), ev_haircut=float(Pp.mean() * HC ** n / den - 1))
        res[n] = o
    return res
def alt_choice(K, fl, pcol='cal'):
    X = K[K.win.isin(['early', 'late']) & (K.player != '') & (K[pcol] >= fl)]
    g = X.groupby(['day', 'player', 'family', 'side']); X = X[g.ticker.transform('size') >= 2]
    if len(X) == 0: return None
    keys = ['day', 'player', 'family', 'side']
    hi_thr = X.sort_values(['threshold', 'ticker'], ascending=[False, True]).groupby(keys).head(1)
    hi_ask = X.sort_values(['a', 'ticker'], ascending=[False, True]).groupby(keys).head(1)
    lo_ask = X.sort_values(['a', 'ticker'], ascending=[True, True]).groupby(keys).head(1)
    out = dict(groups=int(X.groupby(keys).ngroups), floor=fl)
    for nm, Z in (('highest_threshold', hi_thr), ('highest_ask', hi_ask), ('lowest_ask', lo_ask)): out[nm] = cell(Z, f'E144|alt|{fl}|{nm}', pcol)
    m = hi_ask.merge(lo_ask, on=keys, suffixes=('_h', '_l')); m = m.assign(r=m.r_h - m.r_l, game=m.game_h)
    out['diff_highest_ask_minus_lowest_ask'] = dict(gstats(m, f'E144|alt|{fl}|d1'), n=len(m))
    m2 = hi_thr.merge(hi_ask, on=keys, suffixes=('_t', '_h')); m2 = m2.assign(r=m2.r_t - m2.r_h, game=m2.game_t)
    out['diff_highest_threshold_minus_highest_ask'] = dict(gstats(m2, f'E144|alt|{fl}|d2'), n=len(m2), same_leg_share=float((m2.ticker_t == m2.ticker_h).mean()))
    return out
def no_alt(K):
    X = K[K.win.isin(['early', 'late']) & (K.league == 'nba') & (K.side == 'no') & K.family.isin(['player_threes', 'player_points', 'player_rebounds', 'player_assists'])]
    out = {}
    for fam in ['ALL', 'player_threes', 'player_points', 'player_rebounds', 'player_assists']:
        x = X if fam == 'ALL' else X[X.family == fam]
        out[f'{fam}|p>=.85'] = cell(x[x.cal >= .85], f'E144|noalt|{fam}|85', 'cal')
        out[f'{fam}|p>=.80 & ask <= p-.08 (model far above market)'] = cell(x[(x.cal >= .80) & (x.a <= x.cal - .08)], f'E144|noalt|{fam}|gap', 'cal')
    Y = K[K.win.isin(['early', 'late'])]
    out['ANY league/side|p>=.80 & ask <= p-.08'] = cell(Y[(Y.cal >= .80) & (Y.a <= Y.cal - .08)], 'E144|gap|all', 'cal')
    out['ANY league/side|p>=.80 & ask <= p-.15'] = cell(Y[(Y.cal >= .80) & (Y.a <= Y.cal - .15)], 'E144|gap15|all', 'cal')
    return out
def main():
    K = load(); Ks = load(include_sat=True); R = dict(n_rows=len(K), n_sat_excluded=int(len(Ks) - len(K)), days=sorted(K.day.unique()))
    # how often can a YES leg with ask .75 reach cal >= .80?
    R['cal_reachability'] = {lg: dict(w=P['leg_prob'][f'{lg}|prop']['w'], model_needed_at_ask_075_for_cal_080=(0.80 - (1 - P['leg_prob'][f'{lg}|prop']['w']) * 0.75) / P['leg_prob'][f'{lg}|prop']['w'] if P['leg_prob'][f'{lg}|prop']['w'] > 0 else None) for lg in ('nba', 'nhl', 'nfl')}
    R['floor_table'] = floor_table(K)
    R['floor_table_sat_sensitivity'] = [r for r in floor_table(Ks, 'SAT|') if r['kind'] == '>=' and r['group'] == 'ALL']
    R['tickets'] = {f'{pc}|{fl:.2f}': tickets(K, pc, fl) for pc in ('cal', 'raw') for fl in FLOORS}
    R['alt_choice'] = {f'{fl:.2f}': alt_choice(K, fl) for fl in (.75, .80)}
    R['no_alt_basketball'] = no_alt(K)
    json.dump(R, open(os.path.join(H, 'exp144_model_floor_results.json'), 'w'), indent=1, default=str)
    return R
if __name__ == '__main__':
    main(); print('done')
