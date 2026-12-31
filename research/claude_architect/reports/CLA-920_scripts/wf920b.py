#!/usr/bin/env python3
"""CLA-920 part 2: (D) perfect-foresight bound, (E) player penalty-taking (PIM) feature,
(F) price-controlled test on closing alternate totals / puck lines (Oct 2024 - Dec 26 2026).

Parquet/CSV only. Holdout: is_holdout rows and games dated 2026-12-27+ are dropped before any statistic.
Run:  python3 -B wf920b.py
"""
import os, glob, json
import numpy as np, pandas as pd
import wf920 as W

OUT = W.OUT
ODDS = W.ROOT + '/data/odds_api_historical/event_odds/sport=nhl/kind=close_alts/'
NAME = {'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF', 'Carolina Hurricanes': 'CAR',
        'Columbus Blue Jackets': 'CBJ', 'Calgary Flames': 'CGY', 'Chicago Blackhawks': 'CHI', 'Colorado Avalanche': 'COL',
        'Dallas Stars': 'DAL', 'Detroit Red Wings': 'DET', 'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA',
        'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN', 'Montreal Canadiens': 'MTL', 'Montréal Canadiens': 'MTL',
        'New Jersey Devils': 'NJD', 'Nashville Predators': 'NSH', 'New York Islanders': 'NYI', 'New York Rangers': 'NYR',
        'Ottawa Senators': 'OTT', 'Philadelphia Flyers': 'PHI', 'Pittsburgh Penguins': 'PIT', 'Seattle Kraken': 'SEA',
        'San Jose Sharks': 'SJS', 'St Louis Blues': 'STL', 'St. Louis Blues': 'STL', 'Tampa Bay Lightning': 'TBL',
        'Toronto Maple Leafs': 'TOR', 'Utah Hockey Club': 'UTA', 'Utah Mammoth': 'UTA', 'Vancouver Canucks': 'VAN',
        'Vegas Golden Knights': 'VGK', 'Winnipeg Jets': 'WPG', 'Washington Capitals': 'WSH'}


def imp(a):
    a = np.asarray(a, float)
    return np.where(a > 0, 100.0 / (a + 100.0), -a / (-a + 100.0))


def load_alts():
    fr = []
    cols = ['snapshot_ts', 'event_id', 'commence_time', 'home_team', 'away_team', 'bookmaker', 'market', 'outcome',
            'point', 'price']
    for f in glob.glob(ODDS + '*.parquet'):
        fr.append(pd.read_parquet(f, columns=cols))
    d = pd.concat(fr, ignore_index=True)
    d = d[(d.commence_time < '2026-12-27T08:00:00Z') & (d.snapshot_ts < d.commence_time)]
    d = d[d.price.notna() & d.point.notna()].copy()
    d['ip'] = imp(d.price.values)
    # totals: pair Over/Under at same book + point
    tt = d[d.market == 'alternate_totals']
    o = tt[tt.outcome == 'Over'][['event_id', 'bookmaker', 'point', 'ip']].rename(columns={'ip': 'io'})
    u = tt[tt.outcome == 'Under'][['event_id', 'bookmaker', 'point', 'ip']].rename(columns={'ip': 'iu'})
    m = o.merge(u, on=['event_id', 'bookmaker', 'point']).drop_duplicates(['event_id', 'bookmaker', 'point'])
    m['p_over'] = m.io / (m.io + m.iu); m['vig'] = m.io + m.iu - 1
    tot = m.groupby(['event_id', 'point']).agg(p_over=('p_over', 'median'), books=('p_over', 'size'),
                                               vig=('vig', 'median')).reset_index()
    # spreads: home at point h pairs with away at -h
    sp = d[d.market == 'alternate_spreads']
    h = sp[sp.outcome == sp.home_team][['event_id', 'bookmaker', 'point', 'ip']].rename(columns={'ip': 'ih'})
    a = sp[sp.outcome == sp.away_team][['event_id', 'bookmaker', 'point', 'ip']].rename(columns={'ip': 'ia'})
    a['point'] = -a.point
    m = h.merge(a, on=['event_id', 'bookmaker', 'point']).drop_duplicates(['event_id', 'bookmaker', 'point'])
    m['p_home'] = m.ih / (m.ih + m.ia); m['vig'] = m.ih + m.ia - 1
    spr = m.groupby(['event_id', 'point']).agg(p_home=('p_home', 'median'), books=('p_home', 'size'),
                                               vig=('vig', 'median')).reset_index()
    ev = d.drop_duplicates('event_id')[['event_id', 'commence_time', 'home_team', 'away_team']].copy()
    et = pd.to_datetime(ev.commence_time, utc=True) - pd.Timedelta(hours=5)
    ev['date'] = et.dt.strftime('%Y%m%d').astype(int)
    ev['team'] = ev.home_team.map(NAME)
    return tot, spr, ev


def offset_fit(lp, x, y, it=30):
    """logit(y) = lp + a + b*x ; returns (a, b)."""
    X = np.c_[np.ones(len(x)), x]; b = np.zeros(2)
    for _ in range(it):
        p = 1 / (1 + np.exp(-(lp + X @ b))); Wt = p * (1 - p)
        H = (X * Wt[:, None]).T @ X + 1e-6 * np.eye(2)
        st = np.linalg.solve(H, X.T @ (y - p)); b += st
        if np.max(np.abs(st)) < 1e-9:
            break
    return b


def price_test(L, feat, name):
    """L: frame with y, p (market no-vig), date, season, feature column feat (standardised within season, as-of)."""
    L = L[(L.p >= 0.80) & (L.p <= 0.985) & L[feat].notna()].copy()
    if len(L) < 300:
        return dict(leg=name, n=int(len(L)), note='too few')
    y, p = L.y.values.astype(float), L.p.values
    x = L[feat].values
    res = y - p
    m, se = W.cl_se(res, L.date.values)
    out = dict(leg=name, feature=feat, n=int(len(L)), dates=int(L.date.nunique()), mean_p=round(float(p.mean()), 4),
               hit=round(float(y.mean()), 4), gap_pp=round(m * 100, 2), gap_se_pp=round(se * 100, 2),
               brier_mkt=round(float(((p - y) ** 2).mean()), 5))
    bk = []
    for lo_, hi_ in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 0.985)]:
        k = (p >= lo_) & (p < hi_)
        if k.sum() >= 30:
            mm, ss = W.cl_se(res[k], L.date.values[k])
            bk.append(dict(bucket=f'{lo_:.2f}-{hi_:.3f}', n=int(k.sum()), mean_p=round(float(p[k].mean()), 4),
                           hit=round(float(y[k].mean()), 4), gap_pp=round(mm * 100, 2), se_pp=round(ss * 100, 2)))
    out['buckets'] = bk
    # slope of residual on the feature (per 1 SD), date-clustered
    xc = x - x.mean()
    b = float((xc * res).sum() / (xc ** 2).sum())
    infl = xc * (res - res.mean() - b * xc)
    s = pd.Series(infl).groupby(L.date.values).sum().values
    seb = float(np.sqrt((s ** 2).sum()) / (xc ** 2).sum())
    out['slope_pp_per_sd'] = round(b * 100, 2); out['slope_se_pp'] = round(seb * 100, 2)
    out['slope_z'] = round(b / seb, 2) if seb > 0 else None
    # flag cells (quintiles of the feature; features only)
    q20, q80 = np.quantile(x, [0.2, 0.8])
    cells = []
    for tag, k in (('LOW_quintile', x <= q20), ('MID', (x > q20) & (x < q80)), ('HIGH_quintile', x >= q80)):
        mm, ss = W.cl_se(res[k], L.date.values[k])
        cells.append(dict(cell=tag, n=int(k.sum()), mean_p=round(float(p[k].mean()), 4), hit=round(float(y[k].mean()), 4),
                          resid_pp=round(mm * 100, 2), se_pp=round(ss * 100, 2)))
    out['cells'] = cells
    # walk-forward offset logit: train on earlier seasons, test on later
    lp = np.log(p / (1 - p)); d = []
    for S in sorted(L.season.unique())[1:]:
        tr, te = (L.season < S).values, (L.season == S).values
        if tr.sum() < 200 or te.sum() < 50:
            continue
        ab = offset_fit(lp[tr], x[tr], y[tr]); a0 = offset_fit(lp[tr], np.zeros(tr.sum()), y[tr])
        pf = 1 / (1 + np.exp(-(lp[te] + ab[0] + ab[1] * x[te])))
        pc = 1 / (1 + np.exp(-(lp[te] + a0[0])))
        d.append(pd.DataFrame(dict(date=L.date.values[te], dm=(pf - y[te]) ** 2 - (p[te] - y[te]) ** 2,
                                   dc=(pf - y[te]) ** 2 - (pc - y[te]) ** 2)))
    if d:
        d = pd.concat(d)
        m1, s1 = W.cl_se(d.dm.values, d.date.values); m2, s2 = W.cl_se(d.dc.values, d.date.values)
        out['wf'] = dict(n=int(len(d)), brier_feat_minus_mkt=round(m1, 6), se=round(s1, 6), z=round(m1 / s1, 2),
                         brier_feat_minus_recentred_mkt=round(m2, 6), se2=round(s2, 6), z2=round(m2 / s2, 2))
    return out


def part_f(t):
    tot, spr, ev = load_alts()
    h = t[t.home == 1][['gid', 'date', 'season', 'team', 'sf', 'sa', 'lo', 'xo', 'xk', 'm2', 'n_T', 'n_O', 'drawn', 'taken']]
    a = t[t.home == 0][['gid', 'm2', 'xo']].rename(columns={'m2': 'm2_a', 'xo': 'xo_a'})
    g = h.merge(a, on='gid')
    g = ev.merge(g, on=['date', 'team'], how='inner')
    meta = dict(events_with_alts=int(len(ev)), unmapped_home=int(ev.team.isna().sum()), joined=int(len(g)),
                seasons={int(k): int(v) for k, v in g.season.value_counts().sort_index().items()},
                date_min=int(g.date.min()), date_max=int(g.date.max()))
    g = g[(g.n_T >= 10) & (g.n_O >= 10) & g.sf.notna()].copy()
    meta['eligible'] = int(len(g))
    g['tot'] = g.sf + g.sa; g['mar'] = g.sf - g.sa
    # as-of, season-centred indices (z-scores within season; uses features only)
    g['pen_sum'] = (g.m2 + g.m2_a) / (2 * g.lo); g['pen_diff'] = (g.m2 - g.m2_a) / g.lo
    g['xo_sum'] = (g.xo + g.xo_a) / (2 * g.lo)
    for c in ('pen_sum', 'pen_diff', 'xo_sum'):
        g[c + '_z'] = g.groupby('season')[c].transform(lambda s: (s - s.mean()) / s.std())
    g['pen_absdiff_z'] = g.groupby('season').pen_diff.transform(lambda s: (s.abs() - s.abs().mean()) / s.abs().std())
    out = []
    T = tot.merge(g, on='event_id')
    for line in (7.5, 8.5, 9.5):
        L = T[T.point == line].copy(); L['y'] = (L.tot <= line).astype(int); L['p'] = 1 - L.p_over
        out.append(price_test(L, 'pen_sum_z', f'NO Over {line}'))
        if line == 9.5:
            out.append(price_test(L, 'xo_sum_z', f'NO Over {line} (CLA-154 xo index)'))
    for line in (3.5, 4.5):
        L = T[T.point == line].copy(); L['y'] = (L.tot >= line).astype(int); L['p'] = L.p_over
        out.append(price_test(L, 'pen_sum_z', f'YES Over {line}'))
    Sp = spr.merge(g, on='event_id')
    for pt in (-2.5, -3.5):
        L = Sp[Sp.point == pt].copy(); L['y'] = (L.mar <= -pt - 0.5).astype(int) if False else (L.mar < -pt).astype(int)
        L['p'] = 1 - L.p_home
        out.append(price_test(L, 'pen_diff_z', f'NO home {pt} (home wins by {int(-pt + 0.5)}+ fails)'))
        L2 = Sp[Sp.point == -pt].copy(); L2['y'] = (L2.mar > pt).astype(int); L2['p'] = L2.p_home
        out.append(price_test(L2, 'pen_diff_z', f'NO away {pt} (away wins by {int(-pt + 0.5)}+ fails)'))
    # pooled spread NO legs with the absolute edge (blowout-risk reading)
    P = []
    for pt in (-2.5, -3.5):
        L = Sp[Sp.point == pt].copy(); L['y'] = (L.mar < -pt).astype(int); L['p'] = 1 - L.p_home; P.append(L)
        L2 = Sp[Sp.point == -pt].copy(); L2['y'] = (L2.mar > pt).astype(int); L2['p'] = L2.p_home; P.append(L2)
    P = pd.concat(P)
    out.append(price_test(P, 'pen_absdiff_z', 'All spread NO legs (2.5/3.5, both sides) vs |chance edge|'))
    out.append(price_test(P, 'pen_sum_z', 'All spread NO legs (2.5/3.5, both sides) vs whistle volume'))
    # all tail-total NO legs pooled
    Q = []
    for line in (7.5, 8.5, 9.5):
        L = T[T.point == line].copy(); L['y'] = (L.tot <= line).astype(int); L['p'] = 1 - L.p_over; Q.append(L)
    out.append(price_test(pd.concat(Q), 'pen_sum_z', 'All NO Over legs (7.5/8.5/9.5) pooled'))
    meta['vig_median_totals'] = round(float(tot.vig.median()), 4); meta['vig_median_spreads'] = round(float(spr.vig.median()), 4)
    meta['books_median_totals'] = float(tot.books.median())
    return dict(meta=meta, legs=out)


def part_d(t, p):
    """Perfect foresight: realised own-team penalties drawn and taken as extra features."""
    out = []
    tt = t[t.sf.notna() & (t.season >= 2011) & (t.n_T >= 10) & (t.n_O >= 10)].copy()
    baset = ['gfr_T', 'gar_O', 'gfr_O', 'gar_T', 'xgfr_T', 'xgar_O', 'home', 'lg']
    for name, y in {'YES team over 1.5 (2+ goals)': tt.sf >= 2, 'NO team over 4.5 (<=4)': tt.sf <= 4,
                    'NO team over 5.5 (<=5)': tt.sf <= 5}.items():
        tt['y'] = y.astype(int)
        te, coef = W.wf_logit(tt, baset, ['drawn', 'taken'], 'y', 2014)
        r = W.evaluate(te, 'y', name); r['coef'] = {k: coef[k] for k in ('drawn', 'taken')}; out.append(r)
    h = tt[tt.home == 1].copy(); h['tot'] = h.sf + h.sa; h['pens'] = h.drawn + h.taken
    baseg = ['gfr_T', 'gar_T', 'gfr_O', 'gar_O', 'xgfr_T', 'xgar_T', 'xgfr_O', 'xgar_O', 'lg']
    for name, y in {'NO Over 9.5 (total<=9)': h.tot <= 9, 'NO Over 8.5 (total<=8)': h.tot <= 8,
                    'YES Over 3.5 (total>=4)': h.tot >= 4}.items():
        h['y'] = y.astype(int)
        te, coef = W.wf_logit(h, baseg, ['pens'], 'y', 2014)
        r = W.evaluate(te, 'y', name); r['coef'] = {'pens': coef['pens']}; out.append(r)
    cl = W.player_classes(p)
    for name, (sel, y) in cl.items():
        d = p[sel].copy(); d['y'] = y[sel].astype(int)
        te, coef = W.wf_logit(d, W.PBASE, ['drawn'], 'y', 2015)
        r = W.evaluate(te, 'y', name); r['coef'] = {'drawn': coef['drawn']}; out.append(r)
    return out


def part_e(p):
    """Player's own penalty-taking rate (as-of PIM per game) as an added feature."""
    out = []
    base = [c for c in W.PBASE if c != 'pim_r']
    p = p.copy(); p['pim_x_drO'] = p.pim_r * (p.dr_O_i - 1)
    for name, (sel, y) in W.player_classes(p).items():
        d = p[sel].copy(); d['y'] = y[sel].astype(int)
        te, coef = W.wf_logit(d, base, ['pim_r', 'pim_x_drO'], 'y', 2015)
        r = W.evaluate(te, 'y', name); r['coef'] = {k: coef[k] for k in ('pim_r', 'pim_x_drO')}; out.append(r)
    return out


if __name__ == '__main__':
    import sys, resource
    mode = sys.argv[1] if len(sys.argv) > 1 else 'F'
    if mode == 'F':   # light: uses only the saved as-of table and the odds parquet
        t = pd.read_parquet(OUT + 'team_asof920.parquet'); assert t.date.max() < W.HOLD
        F = part_f(t); json.dump(F, open(OUT + 'res920_F.json', 'w'), indent=1)
        print(json.dumps(F['meta']))
        for r in F['legs']:
            print({k: r.get(k) for k in ('leg', 'feature', 'n', 'mean_p', 'hit', 'gap_pp', 'gap_se_pp', 'slope_pp_per_sd', 'slope_se_pp', 'slope_z', 'wf')})
    else:
        t = W.load_team(); assert t.date.max() < W.HOLD
        t = W.asof_team(t)
        p = W.player_frame(t)
        print('player rows', len(p), 'maxrss MB', resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
        D = part_d(t, p); json.dump(D, open(OUT + 'res920_D.json', 'w'), indent=1)
        for r in D:
            print('ORACLE', {k: r[k] for k in ('leg', 'n', 'hit', 'brier_base', 'brier_pen', 'diff', 'se', 'z', 'mean_abs_shift_pp', 'coef')})
        E = part_e(p); json.dump(E, open(OUT + 'res920_E.json', 'w'), indent=1)
        for r in E:
            print('PIM', {k: r[k] for k in ('leg', 'n', 'hit', 'brier_base', 'brier_pen', 'diff', 'se', 'z', 'seasons_improved', 'mean_abs_shift_pp', 'coef')})
    print('maxrss MB', resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
