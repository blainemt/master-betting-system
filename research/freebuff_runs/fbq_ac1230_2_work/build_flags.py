#!/usr/bin/env python3
"""Build compact event flags, star maps, and historical total panels for FBQ-AC1230-2.

Local, lightweight. Reads derived lake tables / raw schedule JSON one file at a time.
Writes only under research/freebuff_runs/fbq_ac1230_2_work/.
"""
import glob
import json
import math
import os
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/fbq_ac1230_2_work'
LAKE = ROOT / 'data/lake'
WORK.mkdir(parents=True, exist_ok=True)

MAJOR_NAT = {
    'abc', 'cbs', 'fox', 'nbc', 'espn', 'espn2', 'espnu', 'fs1', 'tnt', 'tbs',
    'cbssn', 'cbs sports network', 'btn', 'big ten network', 'sec network',
    'acc network', 'secn', 'accn', 'nba tv', 'nba tv usa', 'prime video',
    'amazon prime video', 'nfl network', 'nhl network', 'n sport',
}
STREAM_EXCLUDE = {
    'espn+', 'espn app', 'youtube', 'flosports', 'flo', 'mw+', 'secn+', 'accnx',
    'big ten+', 'btn+', 'soonersports', 'fubo', 'peacock', 'paramount+',
    'max', 'hbo max', 'disney+', 'hulu', 'hulu + live tv', 'sling',
}
NHL_MAJOR = {
    'nhln', 'nhl network', 'espn', 'espn+', 'tnt', 'tbs', 'abc', 'nbc',
    'hbo max', 'max', 'hulu', 'disney+', 'trutv', 'prime video',
}


def norm_name(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ''
    s = str(s).lower().strip()
    s = s.replace('.', ' ').replace("'", '').replace('-', ' ')
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    toks = [t for t in s.split() if t]
    toks = [t for t in toks if t not in {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}]
    return ' '.join(toks)


def norm_li(s):
    toks = norm_name(s).split()
    if not toks:
        return ''
    if len(toks) == 1:
        return toks[0]
    return toks[0][0] + '|' + toks[-1]


def parse_names(v):
    s = '' if v is None else str(v)
    return [x.strip() for x in re.split(r'[,;/|]+', s) if x.strip()]


def is_national_row(market, name, sport):
    m = '' if market is None else str(market).strip().lower()
    if sport in {'NBA', 'NCAAB'}:
        if m != 'national':
            return False, False
        names = [x.lower() for x in parse_names(name)]
        major = any(n in MAJOR_NAT and n not in STREAM_EXCLUDE for n in names)
        return major, True
    if sport == 'NHL':
        # market is N/H/A; parse all broadcast records separately
        return False, False
    return False, False


def holiday_flags(dates):
    """Holiday-week flag: Dec 24-Jan 1, Thanksgiving Thu-Sun, plus day after."""
    d = pd.to_datetime(pd.Series(dates), errors='coerce')
    md = list(zip(d.dt.month, d.dt.day))
    out = []
    for dt in d:
        if pd.isna(dt):
            out.append(False)
            continue
        m, day = dt.month, dt.day
        flag = ((m == 12 and day >= 24) or (m == 1 and day == 1))
        # Thanksgiving = 4th Thursday of November; include Thu-Sun
        if m == 11:
            fourth_thu = [x for x in pd.date_range(f'{dt.year}-11-01', f'{dt.year}-11-30')
                          if x.weekday() == 3]
            if len(fourth_thu) >= 4:
                th = fourth_thu[3].date()
                delta = (dt.date() - th).days
                if 0 <= delta <= 3:
                    flag = True
        out.append(bool(flag))
    return pd.Series(out, index=d.index, dtype=bool)


def american_to_prob(x):
    try:
        x = float(x)
    except Exception:
        return np.nan
    if not np.isfinite(x) or x == 0:
        return np.nan
    if 0 < x < 1:
        return x
    if 1 < x < 30:
        return 1.0 / x
    if abs(x) >= 100:
        return (-x) / (-x + 100.0) if x < 0 else 100.0 / (x + 100.0)
    return np.nan


def build_league_schedule_flags():
    rows = []
    for sp in ['NBA', 'NCAAB']:
        for f in sorted(glob.glob(str(LAKE / f'sport={sp.lower()}/table=schedule/season=*/part.parquet'))):
            import pyarrow.parquet as pq
            avail = set(pq.read_schema(f).names)
            cols = [c for c in ['id', 'date', 'start_date', 'broadcast_market', 'broadcast_name'] if c in avail]
            df = pd.read_parquet(f, columns=cols)
            for r in df.itertuples(index=False):
                bm = getattr(r, 'broadcast_market', None)
                bn = getattr(r, 'broadcast_name', None)
                major, anynat = is_national_row(bm, bn, sp)
                sdate = getattr(r, 'start_date', None)
                if sdate is None or (isinstance(sdate, float) and math.isnan(sdate)) or str(sdate) in {'NaT', 'None'}:
                    sdate = r.date
                dt = pd.to_datetime(sdate, utc=True, errors='coerce')
                if pd.isna(dt):
                    dt = pd.to_datetime(r.date, utc=True, errors='coerce')
                date_et = dt.tz_convert('America/New_York').strftime('%Y-%m-%d') if pd.notna(dt) else None
                rows.append(dict(sport=sp, game_id=str(r.id), national_tv=major,
                                 national_any=anynat, game_date_et=date_et,
                                 broadcast_market=str(bm),
                                 broadcast_name=str(bn), source='lake_schedule'))
    nba = pd.DataFrame(rows)
    nba['holiday'] = holiday_flags(nba['game_date_et'])
    return nba


def build_nhl_flags():
    rows = []
    for f in sorted(glob.glob(str(ROOT / 'data/raw/nhl_v2/schedule/*.json'))):
        d = json.load(open(f))
        for wk in d.get('gameWeek', []) or []:
            for g in wk.get('games', []) or []:
                gid = str(g.get('id'))
                st = g.get('startTimeUTC')
                dt = pd.to_datetime(st, utc=True, errors='coerce')
                date_et = dt.tz_convert('America/New_York').strftime('%Y-%m-%d') if pd.notna(dt) else wk.get('date')
                nets = []
                any_nat = False
                major_nat = False
                for b in g.get('tvBroadcasts', []) or []:
                    mk = str(b.get('market') or '').upper()
                    net = str(b.get('network') or '').strip()
                    cc = str(b.get('countryCode') or '').upper()
                    nets.append(f'{mk}:{cc}:{net}')
                    if mk == 'N':
                        any_nat = True
                        if cc in {'US', ''} and net.lower() in NHL_MAJOR:
                            major_nat = True
                rows.append(dict(sport='NHL', game_id=gid, national_tv=major_nat,
                                 national_any=any_nat, game_date_et=date_et,
                                 broadcast_market=';'.join(nets)[:400],
                                 broadcast_name=';'.join(n for n in nets if n.startswith('N:'))[:400],
                                 source='nhl_schedule_json'))
    out = pd.DataFrame(rows).drop_duplicates(subset=['sport', 'game_id'], keep='last')
    out['holiday'] = holiday_flags(out['game_date_et'])
    return out


def build_nfl_flags():
    g = pd.read_csv(ROOT / 'data/raw/nfl_games.csv',
                    usecols=['game_id', 'season', 'game_type', 'week', 'gameday',
                             'weekday', 'gametime', 'home_score', 'away_score',
                             'total', 'total_line', 'under_odds', 'over_odds',
                             'spread_line', 'espn', 'location'])
    g['game_id'] = g['game_id'].astype(str)
    g['game_date_et'] = g['gameday'].astype(str)
    def is_prime(r):
        wd = str(r.weekday or '')
        tm = str(r.gametime or '')
        try:
            hh = int(tm.split(':')[0]) if ':' in tm else 0
        except Exception:
            hh = 0
        if wd in {'Monday', 'Thursday'}:
            return True
        if wd in {'Sunday', 'Saturday'} and hh >= 20:
            return True
        if str(r.game_date_et or '') in {'2026-12-25', '2026-12-24', '2026-12-26'}:
            return True
        return False
    prim = g.apply(is_prime, axis=1)
    g['national_tv'] = prim
    g['national_any'] = True
    g['holiday'] = holiday_flags(g['game_date_et'])
    g['broadcast_market'] = ''
    g['broadcast_name'] = ''
    g['source'] = 'nfl_games.csv'
    out = g[['game_id', 'game_date_et', 'national_tv', 'national_any', 'holiday',
             'broadcast_market', 'broadcast_name', 'source']].copy()
    out.insert(0, 'sport', 'NFL')
    return g, out


def build_dec_flags(sched_flags, nhl_flags, nfl_flags):
    parts = []
    for sp, df in [('NBA', sched_flags[sched_flags.sport == 'NBA']),
                   ('NCAAB', sched_flags[sched_flags.sport == 'NCAAB']),
                   ('NHL', nhl_flags), ('NFL', nfl_flags)]:
        df = df.copy()
        parts.append(df[['sport', 'game_id', 'national_tv', 'national_any',
                         'holiday', 'game_date_et', 'broadcast_market',
                         'broadcast_name', 'source']])
    out = pd.concat(parts, ignore_index=True)
    out.to_parquet(WORK / 'league_game_flags.parquet', index=False)
    return out


def build_star_maps():
    out_rows = []

    # NBA: prior-season top-30 usage/game (FGA + .44*FTA + TOV), min 20 games
    for season in range(2019, 2027):
        f = LAKE / f'sport=nba/table=player_box/season={season}/part.parquet'
        if not f.exists():
            continue
        df = pd.read_parquet(f, columns=['athlete_display_name', 'minutes', 'did_not_play',
                                         'field_goals_attempted', 'free_throws_attempted',
                                         'turnovers'])
        for c in ['minutes', 'field_goals_attempted', 'free_throws_attempted', 'turnovers']:
            df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0.0)
        if 'did_not_play' in df.columns:
            dnp = df['did_not_play'].astype(str).str.lower().isin(['true', '1', 'yes'])
        else:
            dnp = pd.Series(False, index=df.index)
        df = df[(~dnp) & (df['minutes'] > 0)]
        df['usage_act'] = df['field_goals_attempted'] + 0.44 * df['free_throws_attempted'] + df['turnovers']
        g = df.groupby('athlete_display_name', dropna=False).agg(
            games=('usage_act', 'size'), usage_act=('usage_act', 'sum')).reset_index()
        g = g[(g.games >= 20) & (g.athlete_display_name.notna())]
        g['metric'] = g.usage_act / g.games
        top = g.nlargest(30, 'metric')
        for r in top.itertuples(index=False):
            out_rows.append(dict(sport='NBA', stat_season=season,
                                 star_key=norm_name(r.athlete_display_name),
                                 key_li=norm_li(r.athlete_display_name),
                                 player_name=str(r.athlete_display_name),
                                 metric='usage_actions_pg', metric_value=float(r.metric),
                                 games=int(r.games)))

    # NHL: prior-season top-30 points/game, min 20 games; abbreviated names
    for season in range(2019, 2027):
        f = LAKE / f'sport=nhl/table=player_box/season={season}/part.parquet'
        if not f.exists():
            continue
        df = pd.read_parquet(f, columns=['player_name', 'points'])
        df['points'] = pd.to_numeric(df['points'], errors='coerce')
        df = df[df['player_name'].notna() & df['points'].notna()]
        g = df.groupby('player_name').agg(games=('points', 'size'), points=('points', 'sum')).reset_index()
        g = g[g.games >= 20]
        g['metric'] = g.points / g.games
        top = g.nlargest(30, 'metric')
        for r in top.itertuples(index=False):
            out_rows.append(dict(sport='NHL', stat_season=season,
                                 star_key=norm_li(r.player_name),
                                 key_li=norm_li(r.player_name),
                                 player_name=str(r.player_name),
                                 metric='points_pg', metric_value=float(r.metric),
                                 games=int(r.games)))

    # NFL: prior-season top-30 usage/game (targets + rush attempts), min 8 games
    for season in range(2019, 2026):
        f = LAKE / f'sport=nfl/table=player_box/season={season}/part.parquet'
        if not f.exists():
            continue
        df = pd.read_parquet(f, columns=['athlete_name', 'receivingTargets', 'rushingAttempts'])
        for c in ['receivingTargets', 'rushingAttempts']:
            df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0.0)
        df = df[df['athlete_name'].notna()]
        df['usage'] = df['receivingTargets'] + df['rushingAttempts']
        g = df.groupby('athlete_name').agg(games=('usage', 'size'), usage=('usage', 'sum')).reset_index()
        g = g[g.games >= 8]
        g['metric'] = g.usage / g.games
        top = g.nlargest(30, 'metric')
        for r in top.itertuples(index=False):
            out_rows.append(dict(sport='NFL', stat_season=season,
                                 star_key=norm_name(r.athlete_name),
                                 key_li=norm_li(r.athlete_name),
                                 player_name=str(r.athlete_name),
                                 metric='targets_plus_carries_pg', metric_value=float(r.metric),
                                 games=int(r.games)))

    sm = pd.DataFrame(out_rows)
    # target season labels (prior stat season + 1)
    # NBA/NHL: target label is season ending in stat_season+1 (target end year)
    sm['target_end_year'] = sm['stat_season'] + 1
    # NFL: target label starts in stat_season+1
    sm['target_start_year'] = sm['stat_season'] + 1
    is_nfl = sm['sport'] == 'NFL'
    # NBA/NHL: stat_season=2023 -> target 2023-24. NFL: stat_season=2022 -> target 2023-24.
    sm['target_label'] = (
        sm['stat_season'].astype(int).astype(str) + '-'
        + (sm['stat_season'].astype(int) + 1).astype(str).str[2:]
    )
    sm.loc[is_nfl, 'target_label'] = (
        (sm.loc[is_nfl, 'stat_season'].astype(int) + 1).astype(str) + '-'
        + (sm.loc[is_nfl, 'stat_season'].astype(int) + 2).astype(str).str[2:]
    )
    sm.to_parquet(WORK / 'star_map.parquet', index=False)
    print('star map rows', len(sm), sm.groupby(['sport', 'stat_season']).size().tail(15).to_dict())
    return sm


def build_hist_totals(sched_flags, nfl_games):
    rows = []

    # NFL 2019-2026 completed
    g = nfl_games.copy()
    g = g[(g['season'] >= 2019) & (g['game_type'] == 'REG')]
    g = g[g['home_score'].notna() & g['away_score'].notna() &
          g['total_line'].notna() & (g['total_line'] > 0)]
    for r in g.itertuples(index=False):
        actual = float(r.home_score) + float(r.away_score)
        line = float(r.total_line)
        rows.append(dict(sport='NFL', season_label=str(int(r.season)), date=str(r.gameday),
                         gid=str(r.game_id), total_line=line, actual_total=actual,
                         under_hit=(actual < line), over_hit=(actual > line),
                         push=(actual == line),
                         under_ask=american_to_prob(getattr(r, 'under_odds', np.nan)),
                         over_ask=american_to_prob(getattr(r, 'over_odds', np.nan)),
                         national_tv=bool(r.national_tv), holiday=bool(r.holiday),
                         source='nfl_games.csv'))

    # NBA / NCAAB ESPN closing lines + team_box actual totals
    for sp, seasons in [('NBA', range(2019, 2025)), ('NCAAB', range(2019, 2024))]:
        for season in seasons:
            cf = LAKE / f'sport={sp.lower()}/table=closing_lines_espn/season={season}/part.parquet'
            tf = LAKE / f'sport={sp.lower()}/table=team_box/season={season}/part.parquet'
            if not cf.exists() or not tf.exists():
                continue
            cl = pd.read_parquet(cf, columns=['game_id', 'game_date', 'book', 'total',
                                              'over_odds', 'under_odds'])
            cl['game_id'] = cl['game_id'].astype(str)
            cl = cl[cl['total'].notna() & (cl['total'] > 0)].copy()
            if cl.empty:
                continue
            cl['over_p'] = cl['over_odds'].map(american_to_prob)
            cl['under_p'] = cl['under_odds'].map(american_to_prob)
            agg = cl.groupby('game_id', as_index=False).agg(
                date=('game_date', 'first'), total_line=('total', 'median'),
                over_ask=('over_p', 'median'), under_ask=('under_p', 'median'),
                n_books=('book', 'nunique'))
            tb = pd.read_parquet(tf, columns=['game_id', 'team_score'])
            tb['game_id'] = tb['game_id'].astype(str)
            tb['team_score'] = pd.to_numeric(tb['team_score'], errors='coerce')
            ta = tb.groupby('game_id', as_index=False).agg(
                actual_total=('team_score', 'sum'), n_teams=('team_score', 'count'))
            ta = ta[ta['n_teams'] == 2]
            m = agg.merge(ta, on='game_id', how='inner')
            # schedule flags
            sf = sched_flags[(sched_flags.sport == sp)]
            m = m.merge(sf[['game_id', 'national_tv', 'holiday']].drop_duplicates('game_id'),
                        left_on='game_id', right_on='game_id', how='left')
            m['national_tv'] = m['national_tv'].fillna(False).astype(bool)
            m['holiday'] = m['holiday'].fillna(holiday_flags(m['date'])).astype(bool)
            for r in m.itertuples(index=False):
                actual = float(r.actual_total)
                line = float(r.total_line)
                rows.append(dict(sport=sp,
                                 season_label=f'{season-1}-{str(season)[2:]}',
                                 date=str(r.date), gid=str(r.game_id),
                                 total_line=line, actual_total=actual,
                                 under_hit=(actual < line), over_hit=(actual > line),
                                 push=(actual == line),
                                 under_ask=r.under_ask, over_ask=r.over_ask,
                                 national_tv=bool(r.national_tv),
                                 holiday=bool(r.holiday),
                                 source='lake_closing_lines_espn'))

    ht = pd.DataFrame(rows)
    ht.to_parquet(WORK / 'hist_totals.parquet', index=False)
    print('hist_totals rows', len(ht), ht.groupby(['sport', 'season_label']).size().to_dict())
    return ht


def main():
    sched = build_league_schedule_flags()
    nhl = build_nhl_flags()
    nfl_games, nfl_flags = build_nfl_flags()
    dec_flags = build_dec_flags(sched, nhl, nfl_flags)
    sm = build_star_maps()
    ht = build_hist_totals(sched, nfl_games)

    # audit
    import pyarrow.parquet as pq
    dec = pd.read_parquet(ROOT / 'research/freebuff_runs/fbq_ac1230_3_work/dec_legs.parquet',
                          columns=['sport', 'game_id', 'et_date'])
    uniq = dec.drop_duplicates(['sport', 'game_id'])
    cov = {}
    dec_window = dec_flags[(dec_flags.game_date_et >= '2026-12-03') &
                           (dec_flags.game_date_et <= '2026-12-27')]
    for sp in ['NBA', 'NCAAB', 'NFL', 'NHL']:
        u = uniq[uniq.sport == sp]
        f = dec_window[dec_window.sport == sp]
        matched = u.game_id.astype(str).isin(set(f.game_id.astype(str)))
        cov[sp] = dict(games=int(len(u)), matched=int(matched.sum()),
                       coverage=float(matched.mean()) if len(u) else None,
                       national_tv_games=int(f[f.national_tv].game_id.nunique()),
                       national_any_games=int(f[f.national_any].game_id.nunique()),
                       flags_games=int(f.game_id.nunique()))
    audit = dict(
        dec_game_flag_coverage=cov,
        dec_flags_rows=int(len(dec_flags)),
        star_map_rows=int(len(sm)),
        hist_totals_rows=int(len(ht)),
        hist_totals_by_sport=ht.groupby('sport').size().to_dict(),
        files=['league_game_flags.parquet', 'star_map.parquet', 'hist_totals.parquet'],
    )
    json.dump(audit, open(WORK / 'flags_audit.json', 'w'), indent=2, default=str)
    print(json.dumps(audit, indent=2, default=str)[:4000])


if __name__ == '__main__':
    main()
