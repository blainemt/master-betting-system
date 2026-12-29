"""Phase 4: strictly pre-game schedule/context features per team-game for NBA, NHL, NCAAB.
All features for a team-game use only that team's EARLIER games plus the (pre-game known) date/venue of the game itself.
Output columns per team-game (prefix added by caller): rest, b2b, g3in4, g4in6, g5in8, longrest, travel, tz, alt_vis, alt_home, road_n
  rest      days off before the game (0 = back-to-back), capped at 5, first game of season = 3 (neutral)
  g3in4     this is the 3rd game in 4 calendar days (date[g] - date[g-2] <= 3); g4in6: 4th in 6 days; g5in8: 5th in 8 days
  longrest  rest >= 3 days off
  travel    distance from the previous game's location to this game's location, in 1000 mi (NBA) / 1000 km (NHL) (0 if unknown/first)
  tz        absolute time zones crossed since previous game (hours)
  alt_vis   team is the visitor at a high-altitude arena (NBA: DEN, UTAH(SLC), Mexico City; NHL: COL, UTA, CGY; NCAAB list below)
  alt_home  team is the host at such an arena
  road_n    consecutive non-home games ending with this one (0 for home games)
"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/workspace/master-betting')
D = '/workspace/master-betting/research/matchup_features'
from models.nba_situ.geo import CITY, HOME, miles
from models.nhl_situ.geo import TEAM as NHLT, km as nhl_km
NBA_ALT = {'Denver', 'Salt Lake City', 'Mexico City'}
NHL_ALT = {'COL', 'UTA', 'CGY'}
NCAAB_ALT = {'Wyoming Cowboys', 'Air Force Falcons', 'Colorado Buffaloes', 'Colorado State Rams', 'Denver Pioneers', 'Utah Utes', 'Utah State Aggies',
             'BYU Cougars', 'Weber State Wildcats', 'Northern Colorado Bears', 'New Mexico Lobos', 'Southern Utah Thunderbirds', 'Utah Valley Wolverines',
             'Northern Arizona Lumberjacks', 'Idaho State Bengals'}
FEATS = ['rest', 'b2b', 'g3in4', 'g4in6', 'g5in8', 'longrest', 'travel', 'tz', 'alt_vis', 'alt_home', 'road_n']

def _density(s, group):
    """s: team-game frame with team, date(str), home(0/1), loc. Adds rest/density/road features. Sorted by team,date."""
    s = s.sort_values([group, 'd', 'gid']).reset_index(drop=True)
    g = s.groupby(group)
    gap = (s.d - g.d.shift(1)).dt.days
    s['rest'] = (gap - 1).clip(lower=0, upper=5).fillna(3)
    s['b2b'] = (s.rest == 0).astype(int)
    s['g3in4'] = ((s.d - g.d.shift(2)).dt.days <= 3).astype(int)
    s['g4in6'] = ((s.d - g.d.shift(3)).dt.days <= 5).astype(int)
    s['g5in8'] = ((s.d - g.d.shift(4)).dt.days <= 7).astype(int)
    s['longrest'] = (s.rest >= 3).astype(int)
    # road streak: consecutive away games ending here
    away = (1 - s.home.values) if '_away' not in s else s['_away'].values
    gapv = gap.fillna(999).values
    rn = np.zeros(len(s)); cur = 0; last = None
    for i, (t, a) in enumerate(zip(s[group].values, away)):
        if t != last or gapv[i] > 60: cur = 0; last = t  # new team or new season
        cur = cur + 1 if a == 1 else 0; rn[i] = cur
    s['road_n'] = rn
    return s, g

def nba():
    ev = pd.read_pickle(f'{D}/scratch_events.pkl'); ev = ev[ev.date >= '2026-10-20'].copy()
    rows = []
    for r in ev.itertuples():
        city = r.city if r.city in CITY else HOME.get(r.home)
        for team, opp, h in ((r.home, r.away, 1), (r.away, r.home, 0)):
            rows.append(dict(gid=str(r.event_id), date=r.date, team=team, opp=opp, home=h, vloc=city))
    s = pd.DataFrame(rows); s['d'] = pd.to_datetime(s.date)
    s, g = _density(s, 'team')
    prev = s.groupby('team').vloc.shift(1)
    s['travel'] = [(miles(a, b) or 0.0) / 1000 if isinstance(a, str) else 0.0 for a, b in zip(prev, s.vloc)]
    tzf = lambda c: CITY[c][2] if isinstance(c, str) and c in CITY else np.nan
    s['tz'] = (s.vloc.map(tzf) - prev.map(tzf)).abs().fillna(0)
    alt = s.vloc.isin(NBA_ALT)
    s['alt_vis'] = (alt & (s.home == 0)).astype(int); s['alt_home'] = (alt & (s.home == 1)).astype(int)
    return s[['gid', 'date', 'team', 'opp', 'home'] + FEATS]

def nhl():
    t = pd.read_csv(f'{D}/scratch_nhl_toi.csv.gz', usecols=['gameId', 'gameDate', 'teamAbbrev', 'opponentTeamAbbrev', 'homeRoad'])
    t = t.drop_duplicates(['gameId', 'teamAbbrev']).rename(columns={'gameId': 'gid', 'gameDate': 'date', 'teamAbbrev': 'team', 'opponentTeamAbbrev': 'opp'})
    t['home'] = (t.homeRoad == 'H').astype(int); t['gid'] = t.gid.astype(str)
    t['vloc'] = np.where(t.home == 1, t.team, t.opp)  # arena = home team's city
    t['d'] = pd.to_datetime(t.date)
    s, g = _density(t, 'team')
    prev = s.groupby('team').vloc.shift(1)
    s['travel'] = [nhl_km(a, b) / 1000 if isinstance(a, str) and a in NHLT and b in NHLT else 0.0 for a, b in zip(prev, s.vloc)]
    s['tz'] = [abs(NHLT[b][2] - NHLT[a][2]) if isinstance(a, str) and a in NHLT and b in NHLT else 0.0 for a, b in zip(prev, s.vloc)]
    alt = s.vloc.isin(NHL_ALT)
    s['alt_vis'] = (alt & (s.home == 0)).astype(int); s['alt_home'] = (alt & (s.home == 1)).astype(int)
    return s[['gid', 'date', 'team', 'opp', 'home'] + FEATS]

def ncaab(seasons=(2024, 2025, 2026, 2027)):
    g = pd.read_parquet('/workspace/master-betting/data/cbb/games.parquet')
    g = g[g.season.isin(seasons)]
    rows = []
    for r in g.itertuples():
        ne = bool(r.neutral)
        for team, opp, h, nm in ((r.home_id, r.away_id, 0 if ne else 1, r.home_display), (r.away_id, r.home_id, 0, r.away_display)):
            rows.append(dict(gid=str(r.game_id), date=r.game_day, team=str(team), opp=str(opp), home=h, name=nm, neutral=int(ne), side='home' if team == r.home_id else 'away', season=r.season))
    s = pd.DataFrame(rows); s['d'] = pd.to_datetime(s.date)
    s['_away'] = ((s.side == 'away') & (s.neutral == 0)).astype(int)  # road streak counts true away games only
    s, gg = _density(s, 'team')
    # season boundaries: reset rest at a new season (gap > 120 days -> first game): _density gap handles via cap; fix explicitly
    gap = (s.d - s.groupby('team').d.shift(1)).dt.days
    s.loc[gap > 60, ['rest']] = 3; s['b2b'] = (s.rest == 0).astype(int); s['longrest'] = (s.rest >= 3).astype(int)
    for c, k in (('g3in4', 2), ('g4in6', 3), ('g5in8', 4)):
        lim = {'g3in4': 3, 'g4in6': 5, 'g5in8': 7}[c]; s[c] = ((s.d - s.groupby('team').d.shift(k)).dt.days <= lim).astype(int)
    s['travel'] = 0.0; s['tz'] = 0.0
    host = s[(s.side == 'home')].set_index('gid').name  # arena host by ESPN home label (neutral site -> no altitude flag)
    alt_game = s.gid.map(host).isin(NCAAB_ALT) & (s.neutral == 0)
    s['alt_vis'] = (alt_game & (s.side == 'away')).astype(int); s['alt_home'] = (alt_game & (s.side == 'home')).astype(int)
    return s[['gid', 'date', 'team', 'opp', 'home', 'side', 'neutral', 'season'] + FEATS]

if __name__ == '__main__':
    for nm, f in (('nba', nba), ('nhl', nhl), ('ncaab', ncaab)):
        s = f(); print(nm, s.shape, s.date.min(), s.date.max())
        r = s[s.date >= '2026-11-15']
        print(r[FEATS].describe().T[['mean', 'max']].round(3).T.to_string())
