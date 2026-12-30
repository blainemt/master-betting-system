"""Build graded Kalshi ladder universe (both sides of every rung) from pregame snapshots.
Snapshots DB was extracted read-only. Holdout: slates >= 2026-12-28 are kept in a separate file for the Dec 30 dry run only;
Dec 28-29 rows are dropped entirely."""
import pandas as pd, numpy as np, duckdb, re, unicodedata
L=pd.read_parquet('research/creative/work/ladder_snapshots.parquet')
L['start']=pd.to_datetime(L.start_utc, utc=True, format='ISO8601')
L['fetch']=pd.to_datetime(L.fetched_at, utc=True, format='ISO8601')
L['slate']=(L.start - pd.Timedelta(hours=8)).dt.strftime('%Y-%m-%d')
L=L[(L.slate<'2026-12-28') | (L.slate>='2026-12-30')]
L=L[L.fetch <= L.start - pd.Timedelta(minutes=5)]
L=L.sort_values('fetch').groupby('ticker').tail(1).copy()
print('latest pregame tickers', len(L))

def norm(s):
    if s is None or (isinstance(s,float) and np.isnan(s)): return ''
    s=unicodedata.normalize('NFKD', str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r'[^a-z ]','',s)
    s=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s)
    return ' '.join(s.split())
L['pn']=L.player.map(norm)
parts=L.ticker.str.split('-')
L['game_code']=parts.str[1]
L['subj']=parts.str[2]

STAT={'PTS':'pts','REB':'reb','AST':'ast','3PT':'3pt','PRA':'pra','GOAL':'goal','PASSYDS':'passyds','RECYDS':'recyds','RSHYDS':'rshyds','REC':'rec'}
def mtype(series):
    s=series.replace('PROT','')
    for k in ['TEAMTOTAL','SPREAD','TOTAL','GAME']:
        if s.endswith(k): return k.lower()
    for k,v in STAT.items():
        if s.endswith(k): return 'prop_'+v
    return s
L['mtype']=L.series.map(mtype)
L['prot']=L.series.str.contains('PROT')

c=duckdb.connect()
nba=c.sql("select cast(game_id as varchar) game_id, game_date, athlete_display_name, team_abbreviation team, minutes, points, rebounds, assists, three_point_field_goals_made threes, starter, did_not_play dnp, team_score, opponent_team_score, home_away from 'data/lake/sport=nba/table=player_box/season=2027/*.parquet'").df()
nba['pn']=nba.athlete_display_name.map(norm)
nba['pra']=nba.points+nba.rebounds+nba.assists
nba['played']=(nba.minutes.fillna(0)>0) & (~nba.dnp.fillna(False).astype(bool))
nhl=c.sql("select cast(game_id as varchar) game_id, game_date, player_name, team_abbrev team, goals, assists, points, toi, position from 'data/lake/sport=nhl/table=player_box/season=2027/*.parquet'").df()
# schedules for team scores
nbas=c.sql("select cast(game_id as varchar) game_id, game_date, home_abbreviation home, away_abbreviation away, home_score, away_score from 'data/lake/sport=nba/table=schedule/season=2027/*.parquet' where game_date>='2026-12-20'").df()
nhls=c.sql("select cast(game_id as varchar) game_id, game_date, home_team_abbr home, away_team_abbr away, home_score, away_score from 'data/lake/sport=nhl/table=schedule/season=2027/*.parquet' where game_date>='2026-12-20'").df()
nfl=c.sql("select cast(game_id as varchar) game_id, athlete_name, team_id, receptions, receivingYards, rushingYards, passingYards, week from 'data/lake/sport=nfl/table=player_box/season=2026/*.parquet' where week>=16").df()
nflg=c.sql("select game_id nfl_gid, cast(espn as varchar) game_id, gameday, home_team, away_team, home_score, away_score from 'data/lake/sport=nfl/table=games/season=2026/*.parquet' where week>=16").df()
nfl.to_parquet('research/creative/work/nfl_box.parquet'); nflg.to_parquet('research/creative/work/nfl_games.parquet')
nba.to_parquet('research/creative/work/nba_box.parquet'); nhl.to_parquet('research/creative/work/nhl_box.parquet')
nbas.to_parquet('research/creative/work/nba_sched.parquet'); nhls.to_parquet('research/creative/work/nhl_sched.parquet')
L.to_parquet('research/creative/work/ladder_latest.parquet')
print(L.groupby(['league','slate','mtype']).size().to_string())
print('nba box max', nba.game_date.max(), 'nhl', nhl.game_date.max())
