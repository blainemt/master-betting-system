"""Current-season (2026-27) NBA props: Pinnacle / DraftKings / FanDuel / Bovada last pregame no-vig vs Kalshi last pregame mid, joined to Kalshi settlement values. -> data/pin_panel.parquet"""
import sqlite3, re, numpy as np, pandas as pd
NE='/workspace/master-betting/research/grok_work/nba_edge_2026-11-24'
def nn(s): s=str(s).lower(); s=re.sub(r"[\.\'\-]",'',s); s=re.sub(r'\s+(jr|sr|ii|iii|iv)$','',s.strip()); return re.sub(r'\s+',' ',s)
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True)
q=pd.read_sql("select q.event_id,q.book,q.market,q.selection,q.line,q.price,q.fetched_at,q.player,e.start_utc from quotes q join events e on e.event_id=q.event_id where q.league='nba' and q.book in ('Pinnacle','DraftKings','FanDuel','Bovada') and q.market in ('PROP:player_points','PROP:player_rebounds','PROP:player_assists','PROP:player_threes') and q.selection in ('over','under')",c)
q=q[pd.to_datetime(q.fetched_at,utc=True,format='ISO8601')<pd.to_datetime(q.start_utc,utc=True,format='ISO8601')]
q['pn']=q.player.map(nn)
q=q.sort_values('fetched_at')
last=q.groupby(['event_id','book','market','pn','line','selection']).tail(1)
w=last.pivot_table(index=['event_id','book','market','pn','line'],columns='selection',values='price',aggfunc='last').dropna().reset_index()
ft=last.groupby(['event_id','book','market','pn','line']).fetched_at.max().rename('q_ts').reset_index(); w=w.merge(ft,on=['event_id','book','market','pn','line'])
def imp(o): o=np.asarray(o,float); return np.where(o<0,-o/(-o+100),100/(o+100))
w['io']=imp(w.over); w['iu']=imp(w.under); w['nv']=w.io/(w.io+w.iu); w['ovr']=w.io+w.iu-1
w=w[(w.ovr>-0.01)&(w.ovr<0.2)]
B=w.pivot_table(index=['event_id','market','pn','line'],columns='book',values=['nv','ovr','q_ts'],aggfunc='last')
B.columns=[f'{a}_{b}' for a,b in B.columns]; B=B.reset_index()
L=pd.read_parquet(f'{NE}/ladder_nba.parquet',columns=['event_id','start_utc','ticker','market','player_norm','floor_strike','yes_bid','yes_ask','no_bid','no_ask','fetched_at'])
L=L[pd.to_datetime(L.fetched_at,utc=True,format='ISO8601')<pd.to_datetime(L.start_utc,utc=True,format='ISO8601')].sort_values('fetched_at').groupby('ticker').tail(1)
S=pd.read_parquet(f'{NE}/settle_nba.parquet'); S=S[S.status.isin(['finalized','settled'])&S.result.isin(['yes','no'])]
L=L.merge(S[['ticker','result','exp']],on='ticker')
L['pn']=L.player_norm.map(nn); L['line']=L.floor_strike
K=L.merge(B,on=['event_id','market','pn','line'],how='inner')
K['y']=(K.result=='yes').astype(int); K['mid']=(K.yes_bid+K.yes_ask)/2
K['day']=pd.to_datetime(K.start_utc,utc=True,format='ISO8601').dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
K['k_age_min']=(pd.to_datetime(K.start_utc,utc=True,format='ISO8601')-pd.to_datetime(K.fetched_at,utc=True,format='ISO8601')).dt.total_seconds()/60
if 'q_ts_Pinnacle' in K: K['pin_age_min']=(pd.to_datetime(K.start_utc,utc=True,format='ISO8601')-pd.to_datetime(K.q_ts_Pinnacle,utc=True,format='ISO8601')).dt.total_seconds()/60
K.to_parquet('data/pin_panel.parquet',index=False)
print(len(q),len(w),len(L),len(K)); print(K.notna().sum()); print(K[['k_age_min','pin_age_min']].describe()); print(K.day.value_counts().sort_index())
