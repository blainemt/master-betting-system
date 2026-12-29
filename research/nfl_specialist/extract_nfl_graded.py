"""Extract graded NFL pick_log rows from master.db READ-ONLY (mode=ro URI) -> /tmp/nfl_graded.pkl.
No writes to any live DB."""
import sqlite3, pandas as pd
c=sqlite3.connect('file:data/master.db?mode=ro',uri=True,timeout=60)
q="""select id,shown_at,page,league,event_id,player,market,selection,line,venue,venue_price,venue_implied,
fair_prob,model_prob,blended_prob,cal_p,market_nv,n_books,result,actual,start_utc,leg_key,model_version,paper_only,
freeze_slot,flags,projected_stat,projection_margin,projection_margin_sd,ranking_source,angle
from pick_log where upper(league) in ('NFL','AMERICANFOOTBALL_NFL') and result in ('win','loss')"""
df=pd.read_sql(q,c)
df.to_pickle('/tmp/nfl_graded.pkl')
print(len(df)); print(df.groupby(['venue']).size())
print(df.league.value_counts())
