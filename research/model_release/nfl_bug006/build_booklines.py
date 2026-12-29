"""Consensus pre-kick book lines for 2025 NFL player props from data/odds_hist.db (read-only). One row per (game_id, market, namekey)."""
import sys,sqlite3,pandas as pd,numpy as np
sys.path.insert(0,'/workspace/master-betting')
from models.harness import norm_name
T={'Arizona Cardinals':'ARI','Atlanta Falcons':'ATL','Baltimore Ravens':'BAL','Buffalo Bills':'BUF','Carolina Panthers':'CAR','Chicago Bears':'CHI','Cincinnati Bengals':'CIN','Cleveland Browns':'CLE','Dallas Cowboys':'DAL','Denver Broncos':'DEN','Detroit Lions':'DET','Green Bay Packers':'GB','Houston Texans':'HOU','Indianapolis Colts':'IND','Jacksonville Jaguars':'JAX','Kansas City Chiefs':'KC','Las Vegas Raiders':'LV','Los Angeles Chargers':'LAC','Los Angeles Rams':'LA','Miami Dolphins':'MIA','Minnesota Vikings':'MIN','New England Patriots':'NE','New Orleans Saints':'NO','New York Giants':'NYG','New York Jets':'NYJ','Philadelphia Eagles':'PHI','Pittsburgh Steelers':'PIT','San Francisco 49ers':'SF','Seattle Seahawks':'SEA','Tampa Bay Buccaneers':'TB','Tennessee Titans':'TEN','Washington Commanders':'WAS'}
c=sqlite3.connect('file:/workspace/master-betting/data/odds_hist.db?mode=ro',uri=True)
e=pd.read_sql("select event_id,commence_time,home,away from events where sport='americanfootball_nfl' and commence_time>='2025-08-01'",c)
g=pd.read_csv('/workspace/master-betting/data/raw/nfl_games.csv');g=g[(g.season==2025)]
e['h']=e.home.map(T);e['a']=e.away.map(T);e['day']=pd.to_datetime(e.commence_time).dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
# match on teams (each pair plays once per season in 2025 except rare repeats) and nearest date
m=e.merge(g[['game_id','gameday','home_team','away_team']],left_on=['h','a'],right_on=['home_team','away_team'])
m['dd']=(pd.to_datetime(m.gameday)-pd.to_datetime(m.day)).abs().dt.days;m=m[m.dd<=1];print('events matched',m.event_id.nunique(),'of',len(e))
p=pd.read_sql("select event_id,snapshot_ts,book,market,player,line,over_price,under_price from prop_lines where sport='americanfootball_nfl' and commence_time>='2025-08-01'",c)
p=p.merge(m[['event_id','game_id','commence_time']],on='event_id');p=p[p.snapshot_ts<=p.commence_time]
p=p.sort_values('snapshot_ts').groupby(['game_id','market','player','book'],as_index=False).last()
p['namekey']=p.player.map(norm_name)
o=p.groupby(['game_id','market','namekey'],as_index=False).agg(book_line=('line','median'),nbooks=('book','nunique'),over=('over_price','median'),under=('under_price','median'))
o.to_pickle('work/booklines_2025.pkl');print(len(o),o.market.value_counts().to_dict())
