# (1) Kalshi yes-ask adjustment after ESPN out/doubtful news; (2) did books keep quoting those players afterwards?
import pandas as pd,numpy as np,glob,sys
sys.path.insert(0,'/workspace/master-betting')
from models.harness import norm_name
T0=pd.Timestamp('1970-01-01',tz='UTC'); sec=lambda s:(pd.to_datetime(s,utc=True,format='ISO8601')-T0)/pd.Timedelta('1s')
N=pd.read_parquet('cache/news_event.parquet'); N=N[(N.event_id!='')&N.new_status.isin(['out','doubtful'])]
N['pn']=N.player.map(norm_name); N['t']=sec(N.first_seen_at)
keys={(e,p) for e,p in zip(N.event_id,N.pn)}
P=[]
for f in sorted(glob.glob('cache/ladder_*.parquet')):
    d=pd.read_parquet(f,columns=['event_id','player_norm','market','line','ticker','yes_bid','yes_ask','fetched_at'])
    d=d[d.market.str.startswith('PROP')]; d=d[[(e,p) in keys for e,p in zip(d.event_id.astype(str),d.player_norm.fillna(''))]]
    P.append(d)
K=pd.concat(P); K['t']=sec(K.fetched_at); K['event_id']=K.event_id.astype(str)
res=[]
for r in N.itertuples():
    s=K[(K.event_id==r.event_id)&(K.player_norm==r.pn)]
    if s.empty: continue
    for tk,g in s.groupby('ticker'):
        g=g.sort_values('t'); pre=g[g.t<=r.t]; post=g[g.t>r.t]
        if pre.empty or post.empty: continue
        ya0=pre.yes_ask.iloc[-1]
        if not ya0>=0.15: continue
        hit=post[post.yes_ask<=0.5*ya0]
        res.append(dict(sport=r.sport,status=r.new_status,event=r.event_id,player=r.pn,ticker=tk,ya_pre=ya0,t_news=r.t,
          adj_lag_min=(hit.t.iloc[0]-r.t)/60 if len(hit) else np.nan,follow_min=(post.t.iloc[-1]-r.t)/60,ya_last=post.yes_ask.iloc[-1],first_post_ya=post.yes_ask.iloc[0],
          sample='OOS' if r.t>=pd.Timestamp('2026-12-01',tz='UTC').timestamp() else 'IS'))
D=pd.DataFrame(res).drop_duplicates(['ticker','status','t_news']); D.to_csv('E3_out_players_adjustment.csv',index=False)
print(len(D),D.player.nunique(),'adjusted(<=50% of pre yes_ask):',int(D.adj_lag_min.notna().sum()))
Do=D[D.status=='out']; ev=Do.groupby(['event','player']).t_news.min().reset_index()
keys2={(str(e),p) for e,p in zip(ev.event,ev.player)}
P=[]
for f in sorted(glob.glob('cache/lines_*.parquet')):
    d=pd.read_parquet(f,columns=['source','event_id','market','player','fetched_at'])
    d=d[d.source.isin(['Pinnacle','FanDuel','Bovada'])&d.market.str.startswith('PROP')&d.player.notna()]
    d['pn']=d.player.map(norm_name); d=d[[(str(e),p) in keys2 for e,p in zip(d.event_id,d.pn)]]; P.append(d)
B=pd.concat(P); B['t']=sec(B.fetched_at); rows=[]
for r in ev.itertuples():
    b=B[(B.event_id.astype(str)==str(r.event))&(B.pn==r.player)]
    rows.append(dict(event=r.event,player=r.player,pre_book_rows=int((b.t<=r.t_news).sum()),post_book_rows=int((b.t>r.t_news).sum())))
X=pd.DataFrame(rows); X.to_csv('E3_out_players_book_quotes.csv',index=False)
print(len(X),'pairs; pre>0&post==0:',int(((X.pre_book_rows>0)&(X.post_book_rows==0)).sum()),'; no book rows pre or post:',int(((X.pre_book_rows==0)&(X.post_book_rows==0)).sum()),'; post>0:',int((X.post_book_rows>0).sum()))
