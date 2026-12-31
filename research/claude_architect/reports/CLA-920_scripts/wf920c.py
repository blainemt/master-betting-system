#!/usr/bin/env python3
"""CLA-920 part 3: (G) calibration of closing alternate-line prices on tail legs under three de-vig readings
(side finding from part F), by season; (S) LOG_ONLY shadow rows for the last pre-holdout slate (2026-12-26).
Run: python3 -B wf920c.py
"""
import json, glob
import numpy as np, pandas as pd
import wf920 as W, wf920b as B

OUT = W.OUT


def power_devig(ia, ib):
    """Find k with ia**k + ib**k = 1 (power method); return ia**k."""
    lo, hi = np.ones(len(ia)), np.full(len(ia), 8.0)
    for _ in range(50):
        k = (lo + hi) / 2
        s = ia ** k + ib ** k
        lo = np.where(s > 1, k, lo); hi = np.where(s > 1, hi, k)
    return ia ** ((lo + hi) / 2)


def part_g(t):
    cols = ['snapshot_ts', 'event_id', 'commence_time', 'home_team', 'away_team', 'bookmaker', 'market', 'outcome', 'point', 'price']
    d = pd.concat([pd.read_parquet(f, columns=cols) for f in glob.glob(B.ODDS + '*.parquet')], ignore_index=True)
    d = d[(d.commence_time < '2026-12-27T08:00:00Z') & (d.snapshot_ts < d.commence_time) & d.price.notna() & d.point.notna()].copy()
    d = d[(d.price >= 100) | (d.price <= -100)]
    d['ip'] = B.imp(d.price.values)
    ev = d.drop_duplicates('event_id')[['event_id', 'commence_time', 'home_team']].copy()
    ev['date'] = (pd.to_datetime(ev.commence_time, utc=True) - pd.Timedelta(hours=5)).dt.strftime('%Y%m%d').astype(int)
    ev['team'] = ev.home_team.map(B.NAME)
    g = ev.merge(t[t.home == 1][['gid', 'date', 'season', 'team', 'sf', 'sa']], on=['date', 'team'])
    g = g[g.sf.notna()]; g['tot'] = g.sf + g.sa; g['mar'] = g.sf - g.sa
    rows = []
    tt = d[d.market == 'alternate_totals']
    o = tt[tt.outcome == 'Over'][['event_id', 'bookmaker', 'point', 'ip']].rename(columns={'ip': 'i_yes'})
    u = tt[tt.outcome == 'Under'][['event_id', 'bookmaker', 'point', 'ip']].rename(columns={'ip': 'i_no'})
    m = o.merge(u, on=['event_id', 'bookmaker', 'point']).drop_duplicates(['event_id', 'bookmaker', 'point']).merge(g, on='event_id')
    for line in (8.5, 9.5):       # leg = NO Over (Under side)
        x = m[m.point == line].copy(); x['leg'] = f'NO Over {line}'; x['y'] = (x.tot <= line).astype(int)
        x['i_leg'], x['i_oth'] = x.i_no, x.i_yes; rows.append(x)
    for line in (3.5,):           # leg = YES Over
        x = m[m.point == line].copy(); x['leg'] = f'YES Over {line}'; x['y'] = (x.tot >= line).astype(int)
        x['i_leg'], x['i_oth'] = x.i_yes, x.i_no; rows.append(x)
    sp = d[d.market == 'alternate_spreads']
    h = sp[sp.outcome == sp.home_team][['event_id', 'bookmaker', 'point', 'ip']].rename(columns={'ip': 'ih'})
    a = sp[sp.outcome == sp.away_team][['event_id', 'bookmaker', 'point', 'ip']].rename(columns={'ip': 'ia'}); a['point'] = -a.point
    s = h.merge(a, on=['event_id', 'bookmaker', 'point']).drop_duplicates(['event_id', 'bookmaker', 'point']).merge(g, on='event_id')
    for pt in (-2.5, -3.5):
        x = s[s.point == pt].copy(); x['leg'] = f'NO home {pt}'; x['y'] = (x.mar < -pt).astype(int); x['i_leg'], x['i_oth'] = x.ia, x.ih; rows.append(x)
        x = s[s.point == -pt].copy(); x['leg'] = f'NO away {pt}'; x['y'] = (x.mar > pt).astype(int); x['i_leg'], x['i_oth'] = x.ih, x.ia; rows.append(x)
    r = pd.concat(rows, ignore_index=True)
    r['p_prop'] = r.i_leg / (r.i_leg + r.i_oth)
    r['p_pow'] = power_devig(r.i_leg.values, r.i_oth.values)
    r['p_raw'] = r.i_leg
    # one row per event x leg: median across books
    e = r.groupby(['event_id', 'leg', 'date', 'season']).agg(y=('y', 'first'), p_prop=('p_prop', 'median'), p_pow=('p_pow', 'median'),
                                                             p_raw=('p_raw', 'median'), books=('y', 'size')).reset_index()
    e = e[(e.p_prop >= 0.80) & (e.p_prop <= 0.985)]
    out = []

    def blk(x, tag):
        o = dict(group=tag, n=int(len(x)), dates=int(x.date.nunique()), hit=round(float(x.y.mean()), 4))
        for c in ('p_prop', 'p_pow', 'p_raw'):
            mm, ss = W.cl_se((x.y - x[c]).values, x.date.values)
            o[c] = round(float(x[c].mean()), 4); o[c + '_gap_pp'] = round(mm * 100, 2); o[c + '_se_pp'] = round(ss * 100, 2)
            o[c + '_brier'] = round(float(((x[c] - x.y) ** 2).mean()), 5)
        return o
    out.append(blk(e, 'ALL tail legs (prop p 0.80-0.985)'))
    for leg, x in e.groupby('leg'):
        out.append(blk(x, leg))
    for s_, x in e.groupby('season'):
        out.append(blk(x, f'season {int(s_)}'))
    for lo_, hi_ in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 0.985)]:
        out.append(blk(e[(e.p_prop >= lo_) & (e.p_prop < hi_)], f'prop bucket {lo_:.2f}-{hi_:.3f}'))
    for lo_, hi_ in [(0.85, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 1.0)]:
        x = e[(e.p_pow >= lo_) & (e.p_pow < hi_)]
        if len(x) >= 50:
            out.append(blk(x, f'power bucket {lo_:.2f}-{hi_:.2f}'))
    # walk-forward: season S tested with nothing fitted (power method has no parameter); Brier difference power - prop
    dd = (e.p_pow - e.y) ** 2 - (e.p_prop - e.y) ** 2
    m1, s1 = W.cl_se(dd.values, e.date.values)
    d2 = (e.p_raw - e.y) ** 2 - (e.p_prop - e.y) ** 2
    m2, s2 = W.cl_se(d2.values, e.date.values)
    summ = dict(n=int(len(e)), brier_power_minus_prop=round(m1, 6), se=round(s1, 6), z=round(m1 / s1, 2),
                brier_raw_minus_prop=round(m2, 6), se_raw=round(s2, 6), z_raw=round(m2 / s2, 2))
    # walk-forward blend p = w*prop + (1-w)*power, w fitted on earlier seasons only (grid, Brier)
    wf = []
    for S in sorted(e.season.unique())[1:]:
        tr, te = e[e.season < S], e[e.season == S]
        ws = np.arange(0, 1.0001, 0.05)
        br = [(((w * tr.p_prop + (1 - w) * tr.p_pow) - tr.y) ** 2).mean() for w in ws]
        w = float(ws[int(np.argmin(br))])
        pb = w * te.p_prop + (1 - w) * te.p_pow
        mg, sg = W.cl_se((te.y - pb).values, te.date.values)
        d1, s1_ = W.cl_se(((pb - te.y) ** 2 - (te.p_prop - te.y) ** 2).values, te.date.values)
        d2_, s2_ = W.cl_se(((pb - te.y) ** 2 - (te.p_pow - te.y) ** 2).values, te.date.values)
        k = pb >= 0.90
        wf.append(dict(test_season=int(S), w_prop=w, n=int(len(te)), hit=round(float(te.y.mean()), 4), mean_p=round(float(pb.mean()), 4),
                       gap_pp=round(mg * 100, 2), se_pp=round(sg * 100, 2),
                       brier_blend_minus_prop=round(d1, 6), z_vs_prop=round(d1 / s1_, 2),
                       brier_blend_minus_power=round(d2_, 6), z_vs_power=round(d2_ / s2_, 2),
                       n_90plus=int(k.sum()), p_90plus=round(float(pb[k].mean()), 4), hit_90plus=round(float(te.y[k].mean()), 4)))
    summ['blend_walk_forward'] = wf
    return dict(summary=summ, rows=out)


def part_s(t):
    x = t[(t.date == 20261226) & (t.home == 1)]
    a = t[(t.date == 20261226) & (t.home == 0)].set_index('gid')
    rows = []
    for _, r in x.iterrows():
        o = a.loc[r.gid]
        lo = float(r.lo)
        rows.append(dict(schema='cla920.nhl06.v1', slate_date='2026-12-26', gid=int(r.gid), home=r.team, away=o.team,
                         asof_cutoff='2026-12-25', league_level_pen_per_team_game=round(lo, 3),
                         home_games=int(r.n_T), away_games=int(o.n_T),
                         home_draw_idx=round(float(r.dr_T / lo), 3), home_take_idx=round(float(r.tk_T / lo), 3),
                         away_draw_idx=round(float(o.dr_T / lo), 3), away_take_idx=round(float(o.tk_T / lo), 3),
                         xo_home=round(float(r.xo), 3), xo_away=round(float(o.xo), 3),
                         m2_home=None if r.m2 != r.m2 else round(float(r.m2), 3), m2_away=None if o.m2 != o.m2 else round(float(o.m2), 3),
                         whistle_idx=None if r.m2 != r.m2 else round(float((r.m2 + o.m2) / (2 * lo)), 3),
                         chance_edge_idx=None if r.m2 != r.m2 else round(float((r.m2 - o.m2) / lo), 3),
                         eligible=bool(r.n_T >= 10 and o.n_T >= 10), prob_adjustment=0.0, gate_effect='NONE',
                         action='LOG_ONLY', stake_change_usd=0.0,
                         postmortem=dict(drawn_home=int(r.drawn), drawn_away=int(o.drawn))))
    with open(OUT + 'shadow920_2026-12-26.jsonl', 'w') as f:
        for r in rows:
            f.write(json.dumps(r) + '\n')
    return len(rows)


if __name__ == '__main__':
    t = pd.read_parquet(OUT + 'team_asof920.parquet'); assert t.date.max() < W.HOLD
    G = part_g(t); json.dump(G, open(OUT + 'res920_G.json', 'w'), indent=1)
    print(G['summary'])
    for r in G['rows']:
        print({k: r[k] for k in ('group', 'n', 'hit', 'p_prop', 'p_prop_gap_pp', 'p_prop_se_pp', 'p_pow', 'p_pow_gap_pp', 'p_pow_se_pp', 'p_raw', 'p_raw_gap_pp', 'p_raw_se_pp')})
    print('shadow rows', part_s(t))
