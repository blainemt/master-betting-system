import sqlite3,json,math,sys
import pandas as pd, numpy as np
c=sqlite3.connect('file:data/master.db?mode=ro',uri=True,timeout=60)
mx=list(c.execute('select max(id) from pick_log'))[0][0]
q=f"""select id,shown_at,league,event_id,player,market,selection,line,venue,venue_price,venue_implied,model_prob,cal_p,market_nv,fair_prob,result,start_utc,leg_key,model_version,paper_only,freeze_slot,flags
from pick_log where id>{mx-170000} and venue in ('Dabble','Kalshi') and result in ('win','loss')"""
df=pd.read_sql(q,c)
df['start']=pd.to_datetime(df.start_utc,utc=True,errors='coerce')
df['shown']=pd.to_datetime(df.shown_at,utc=True,errors='coerce')
df['pt_date']=(df.start.dt.tz_convert('America/Los_Angeles')).dt.strftime('%Y-%m-%d')
df['pre']=df.shown<df.start
df=df[df.pre]
# first pregame forecast per contract (venue+leg_key)
df=df.sort_values(['shown','id']).drop_duplicates(['venue','leg_key'],keep='first')
df['y']=(df.result=='win').astype(int)
df.to_pickle('/tmp/calib_df.pkl')
print(len(df),df.pt_date.min(),df.pt_date.max())
print(df.groupby(['venue','league']).size())
