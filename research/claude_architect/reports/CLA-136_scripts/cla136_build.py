#!/usr/bin/env python3
"""CLA-136 build step: as-of 'yards before contact' twins for NFL running backs.
Read-only on repo data; writes only into this folder. No database is opened.
Inputs : data/raw/nfl_week_2020..2025.csv, data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv,
         data/_guardian_backfill/2026-12-26/nfl/play_by_play_2026.csv.gz,
         research/claude_architect/reports/CLA-108_scripts/rb.jsonl
Outputs: tg_ms.csv (multi-season team-game twins), tg_pbp26.csv (2026 play-level twins),
         pl_pbp26.csv (2026 player twins), panel.csv (RB panel + twins)
"""
import pandas as pd, numpy as np

ROOT = '/workspace/master-betting/'
OUT = ROOT + 'research/claude_architect/reports/CLA-136_scripts/'
W = 8           # window: last 8 same-season games
MING = 3        # minimum prior games
MINC_MATE = 20  # minimum team-mate carries in window

# ---------- 1. weekly files -> RB rows ----------
fr = []
for s in range(2020, 2027):
    fn = ROOT + ('data/raw/nfl_week_%d.csv' % s if s < 2026 else 'data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv')
    d = pd.read_csv(fn, low_memory=False, usecols=['player_id', 'position', 'season', 'week', 'game_id', 'team', 'opponent_team',
                                                   'carries', 'rushing_yards', 'rushing_first_downs', 'rushing_epa', 'rushing_10', 'rushing_20'])
    fr.append(d)
wk = pd.concat(fr, ignore_index=True)
rbw = wk[(wk.position.isin(['RB', 'FB'])) & (wk.carries > 0)].copy()
rbw['rushing_epa'] = rbw.rushing_epa.fillna(0.0)
rbw = rbw.rename(columns=dict(player_id='pid', game_id='g', team='tm', opponent_team='opp', season='s', week='w',
                              carries='car', rushing_yards='yds', rushing_first_downs='fd', rushing_epa='epa',
                              rushing_10='x10', rushing_20='x20'))
rbw['t'] = rbw.s * 100 + rbw.w
tg = rbw.groupby(['s', 'w', 't', 'g', 'tm', 'opp'], as_index=False)[['car', 'yds', 'fd', 'epa', 'x10', 'x20']].sum()


def asof(df, key, pref, cols=('car', 'yds', 'fd', 'epa', 'x10')):
    """Sums over the previous W same-season games of `key`, excluding the current game (strictly prior)."""
    out = []
    for (s, k), gdf in df.sort_values('t').groupby(['s', key]):
        gdf = gdf.reset_index(drop=True)
        for i in range(len(gdf)):
            prev = gdf.iloc[max(0, i - W):i]
            r = dict(g=gdf.g[i])
            r[key] = k
            r[pref + 'n'] = len(prev)
            for c in cols:
                r[pref + c] = prev[c].sum() if len(prev) else np.nan
            out.append(r)
    return pd.DataFrame(out)


off = asof(tg, 'tm', 'o_')
dfn = asof(tg, 'opp', 'd_')
for p, d in (('o_', off), ('d_', dfn)):
    ok = (d[p + 'n'] >= MING) & (d[p + 'car'] > 0)
    d[p + 'ypc8'] = np.where(ok, d[p + 'yds'] / d[p + 'car'], np.nan)
    d[p + 'fd8'] = np.where(ok, d[p + 'fd'] / d[p + 'car'], np.nan)
    d[p + 'epa8'] = np.where(ok, d[p + 'epa'] / d[p + 'car'], np.nan)
    d[p + 'x10_8'] = np.where(ok, d[p + 'x10'] / d[p + 'car'], np.nan)
    d[p + 'grind8'] = np.where(ok, (d[p + 'fd'] - d[p + 'x10']) / d[p + 'car'], np.nan)
ms = tg[['s', 'w', 't', 'g', 'tm', 'opp', 'car', 'yds', 'fd', 'epa', 'x10']].merge(
    off[['g', 'tm', 'o_n', 'o_ypc8', 'o_fd8', 'o_epa8', 'o_x10_8', 'o_grind8']], on=['g', 'tm'], how='left').merge(
    dfn[['g', 'opp', 'd_n', 'd_ypc8', 'd_fd8', 'd_epa8', 'd_x10_8', 'd_grind8']], on=['g', 'opp'], how='left')
ms.to_csv(OUT + 'tg_ms.csv', index=False)

# team-mate-excluded YPC: team window sums minus the player's own carries in the same window
own = []
tgi = dict((k, v.sort_values('t').reset_index(drop=True)) for k, v in tg.groupby(['s', 'tm']))
pgi = dict((k, v) for k, v in rbw.groupby(['s', 'tm']))
for (s, tm), gdf in tgi.items():
    pl = pgi[(s, tm)]
    for i in range(len(gdf)):
        prevg = set(gdf.g.iloc[max(0, i - W):i])
        if len(prevg) < MING:
            continue
        sub = pl[pl.g.isin(prevg)]
        tc, ty = sub.car.sum(), sub.yds.sum()
        ag = sub.groupby('pid')[['car', 'yds']].sum()
        for pid in pl[pl.g == gdf.g[i]].pid.unique():
            oc = ag.car.get(pid, 0)
            oy = ag.yds.get(pid, 0)
            mc, my = tc - oc, ty - oy
            own.append(dict(g=gdf.g[i], pid=pid, own_car8=oc, own_ypc8=(oy / oc if oc >= 20 else np.nan),
                            mate_car8=mc, mate_ypc8=(my / mc if mc >= MINC_MATE else np.nan)))
own = pd.DataFrame(own)

# ---------- 2. 2026 play-by-play twins ----------
pb = pd.read_csv(ROOT + 'data/_guardian_backfill/2026-12-26/nfl/play_by_play_2026.csv.gz', low_memory=False,
                 usecols=['game_id', 'week', 'posteam', 'defteam', 'rush_attempt', 'qb_kneel', 'qb_scramble', 'two_point_attempt',
                          'yards_gained', 'rusher_player_id', 'tackled_for_loss'])
rbids = set(wk[wk.position.isin(['RB', 'FB'])].player_id.dropna())
ru = pb[(pb.rush_attempt == 1) & (pb.qb_kneel == 0) & (pb.qb_scramble == 0) & (pb.two_point_attempt == 0) & pb.rusher_player_id.isin(rbids)].copy()
y = ru.yards_gained.astype(float)
ru['stuff'] = (y <= 0).astype(int)
ru['p4'] = (y >= 4).astype(int)
# Football Outsiders line-yards weights: losses 120%, 0-4 yards 100%, 5-10 yards 50%, 11+ yards 0%
ru['ly'] = np.where(y < 0, 1.2 * y, np.where(y <= 4, y, np.where(y <= 10, 4 + 0.5 * (y - 4), 7.0)))
ru['ofy'] = y - ru['ly']   # second-level and open-field yards, credited to the back
ru['car'] = 1
ru['yds'] = y
ru['tfl'] = ru.tackled_for_loss.fillna(0)
ru = ru.rename(columns=dict(game_id='g', week='w', posteam='tm', defteam='opp', rusher_player_id='pid'))
ru['s'] = 2026
ru['t'] = 202600 + ru.w
pcols = ('car', 'yds', 'stuff', 'p4', 'ly', 'ofy', 'tfl')
tgp = ru.groupby(['s', 'w', 't', 'g', 'tm', 'opp'], as_index=False)[list(pcols)].sum()
po = asof(tgp, 'tm', 'po_', pcols)
pdn = asof(tgp, 'opp', 'pd_', pcols)
for p, d in (('po_', po), ('pd_', pdn)):
    ok = (d[p + 'n'] >= MING) & (d[p + 'car'] > 0)
    for c in ('stuff', 'p4', 'ly', 'ofy', 'tfl', 'yds'):
        d[p + c + '8'] = np.where(ok, d[p + c] / d[p + 'car'], np.nan)
tgp.merge(po[['g', 'tm', 'po_n', 'po_stuff8', 'po_p48', 'po_ly8', 'po_ofy8', 'po_tfl8', 'po_yds8']], on=['g', 'tm'], how='left').merge(
    pdn[['g', 'opp', 'pd_n', 'pd_stuff8', 'pd_p48', 'pd_ly8', 'pd_ofy8', 'pd_tfl8', 'pd_yds8']], on=['g', 'opp'], how='left').to_csv(OUT + 'tg_pbp26.csv', index=False)
# player season-to-date (strictly prior weeks)
pg = ru.groupby(['pid', 'g', 'w'], as_index=False)[['car', 'yds', 'stuff', 'ly', 'ofy', 'p4']].sum().sort_values(['pid', 'w'])
for c in ('car', 'yds', 'stuff', 'ly', 'ofy', 'p4'):
    pg['c_' + c] = pg.groupby('pid')[c].cumsum() - pg[c]
okp = pg.c_car >= 30
pg['pl_stuff'] = np.where(okp, pg.c_stuff / pg.c_car, np.nan)
pg['pl_ly'] = np.where(okp, pg.c_ly / pg.c_car, np.nan)
pg['pl_ofy'] = np.where(okp, pg.c_ofy / pg.c_car, np.nan)
pg['g_stuff'] = pg.stuff
pg['g_ly'] = pg.ly
pg['g_car_pbp'] = pg.car
pg['g_yds_pbp'] = pg.yds
pgo = pg[['pid', 'g', 'w', 'c_car', 'pl_stuff', 'pl_ly', 'pl_ofy', 'g_stuff', 'g_ly', 'g_car_pbp', 'g_yds_pbp']]
pgo.to_csv(OUT + 'pl_pbp26.csv', index=False)

# ---------- 3. panel ----------
rb = pd.read_json(ROOT + 'research/claude_architect/reports/CLA-108_scripts/rb.jsonl', lines=True)
pan = rb.merge(off[['g', 'tm', 'o_n', 'o_ypc8', 'o_fd8', 'o_epa8', 'o_x10_8', 'o_grind8']], on=['g', 'tm'], how='left')
pan = pan.merge(dfn[['g', 'opp', 'd_n', 'd_ypc8', 'd_fd8', 'd_epa8', 'd_x10_8', 'd_grind8']], on=['g', 'opp'], how='left')
pan = pan.merge(own, on=['g', 'pid'], how='left')
pan = pan.merge(po[['g', 'tm', 'po_stuff8', 'po_p48', 'po_ly8', 'po_ofy8', 'po_tfl8']], on=['g', 'tm'], how='left')
pan = pan.merge(pdn[['g', 'opp', 'pd_stuff8', 'pd_p48', 'pd_ly8', 'pd_ofy8', 'pd_tfl8']], on=['g', 'opp'], how='left')
pan = pan.merge(pgo.drop(columns=['w']), on=['pid', 'g'], how='left')
for k in ('ypc', 'fd', 'epa', 'grind'):
    pan['m_' + k + '8'] = pan['o_' + k + '8'] + pan['d_' + k + '8']   # matchup sum; the league mean is absorbed by the intercept
pan['m_x10_8'] = pan['o_x10_8'] + pan['d_x10_8']
pan['m_mate8'] = pan['mate_ypc8'] + pan['d_ypc8']
pan['pm_stuff8'] = pan['po_stuff8'] + pan['pd_stuff8']
pan['pm_ly8'] = pan['po_ly8'] + pan['pd_ly8']
pan['pm_ofy8'] = pan['po_ofy8'] + pan['pd_ofy8']
pan['wk'] = pan.s * 100 + pan.w
pan.to_csv(OUT + 'panel.csv', index=False)
print('weekly RB rows', len(rbw), 'team-games', len(tg), 'pbp RB carries', len(ru), 'pbp team-games', len(tgp), 'panel', pan.shape)
print(pan[['o_ypc8', 'd_ypc8', 'mate_ypc8', 'o_fd8', 'o_epa8', 'o_x10_8', 'o_grind8', 'po_stuff8', 'po_ly8', 'pd_stuff8', 'pd_ly8', 'pl_stuff', 'pl_ly']].describe().T[['count', 'mean', 'std', 'min', 'max']].round(4))
chk = pan[(pan.s == 2026) & pan.g_car_pbp.notna()]
print('2026 pbp-vs-weekly check: rows', len(chk), 'of', int((pan.s == 2026).sum()), 'carries equal', round((chk.g_car_pbp == chk.car).mean(), 4), 'yards equal', round((chk.g_yds_pbp == chk.ry).mean(), 4))
print('league means 2020-26 (RB): ypc', round(tg.yds.sum() / tg.car.sum(), 3), 'fd', round(tg.fd.sum() / tg.car.sum(), 4), 'epa', round(tg.epa.sum() / tg.car.sum(), 4), 'x10', round(tg.x10.sum() / tg.car.sum(), 4))
print('2026 pbp league: stuff', round(ru.stuff.mean(), 4), 'ly/car', round(ru.ly.mean(), 3), 'ypc', round(ru.yds.mean(), 3), 'p4', round(ru.p4.mean(), 4), 'tfl', round(ru.tfl.mean(), 4), 'ofy', round(ru.ofy.mean(), 3))
