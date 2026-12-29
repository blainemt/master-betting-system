"""Extract graded pregame Kalshi rungs (game lines + player props) from pick_log.
One row per leg_key: the LAST snapshot shown >= 15 min before start (decision-time proxy). Read-only."""
import sqlite3, pandas as pd
ROOT='/workspace/master-betting'
c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True)
q="""SELECT p.id,p.shown_at,p.league,p.event_id,p.player,p.market,p.selection,p.line,p.venue_implied AS ask,
 p.fair_prob,p.model_prob,p.market_nv,p.cal_p,p.result,p.leg_key,e.start_utc,e.home_abbr,e.away_abbr,e.home_score,e.away_score
 FROM pick_log p JOIN events e USING(event_id)
 WHERE p.venue='Kalshi' AND p.result IN ('win','loss') AND p.venue_implied>0 AND p.venue_implied<1"""
d=pd.read_sql(q,c)
d['shown']=pd.to_datetime(d.shown_at,utc=True,format='ISO8601'); d['start']=pd.to_datetime(d.start_utc,utc=True,format='ISO8601')
d=d[d.shown<=d.start-pd.Timedelta(minutes=15)]
d=d.sort_values(['leg_key','shown']).groupby('leg_key').tail(1)
d['y']=(d.result=='win').astype(int)
d['date']=d.start.dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
d['mins_before']=(d.start-d.shown).dt.total_seconds()/60
d.drop(columns=['shown','start']).to_parquet('rungs.parquet')
print(len(d)); print(d.groupby(['league','market']).size().sort_values().tail(30)); print(d.mins_before.describe())
