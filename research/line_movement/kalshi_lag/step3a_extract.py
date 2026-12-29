import sys,os,time; sys.path.insert(0,'.')
import pandas as pd
from _ro import ro
which=sys.argv[1]
c=ro('/workspace/master-betting/data/snapshots.db')
CH=500000
if which=='ladder':
    mx=6191453
    sql="select id,league,event_id,ticker,market,player_norm,line,threshold,yes_bid,yes_ask,no_bid,no_ask,yes_bid_size,yes_ask_size,no_bid_size,no_ask_size,last_price,fetched_at from kalshi_ladder_snapshot where id>=? and id<?"
else:
    mx=5672103
    sql="select id,source,league,event_id,market,player,selection,line,price,fetched_at,slot from line_snapshot where id>=? and id<? and source in ('Pinnacle','FanDuel','Bovada','Kalshi','DraftKings')"
for lo in range(1,mx+1,CH):
    fn=f'cache/{which}_{lo:08d}.parquet'
    if os.path.exists(fn): continue
    t=time.time()
    cur=c.execute(sql,(lo,lo+CH)); cols=[d[0] for d in cur.description]
    df=pd.DataFrame(cur.fetchall(),columns=cols)
    df.to_parquet(fn); print(which,lo,len(df),round(time.time()-t,1),flush=True)
print('DONE',which,flush=True)
