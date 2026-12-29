import sqlite3, pandas as pd
c=sqlite3.connect('file:data/master.db?mode=ro',uri=True,timeout=60)
q="""select p.id,p.shown_at,p.league,p.event_id,p.player,p.market,p.selection,p.line,p.venue,p.venue_price,p.venue_implied,
p.fair_prob,p.model_prob,p.blended_prob,p.cal_p,p.market_nv,p.result,p.actual,p.start_utc,p.leg_key,p.flags,p.projected_stat,p.ranking_source,
e.start_utc est, e.home_abbr, e.away_abbr
from pick_log p left join events e using(event_id) where p.league='nfl'"""
df=pd.read_sql(q,c); df.to_pickle('/tmp/cos065_picklog.pkl')
print(len(df)); print(df.selection.value_counts(dropna=False).head(20))
print(df.groupby(['market','venue']).start_utc.max())
