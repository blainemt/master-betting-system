import sys,glob,json,numpy as np,pandas as pd
sys.path.insert(0,'/workspace/master-betting')
from models.harness import norm_name
T0=pd.Timestamp('1970-01-01',tz='UTC')
sec=lambda s:(pd.to_datetime(s,utc=True,format='ISO8601')-T0)/pd.Timedelta('1s')
N=pd.read_parquet('cache/news_event.parquet')
N=N[(N.event_id!='')&N.player.notna()&(N.player!='')]
N['t']=sec(N.first_seen_at); N['pn']=N.player.map(norm_name); N['tprev']=sec(N.prev_seen_at)
print('news with event_id+player:',len(N),N.groupby(['sport','kind','new_status']).size().to_string(),flush=True)
# A) news-linked book moves
R=pd.read_csv('E3_events_thr3.csv'); R=R[(R.grp=='move')&(R.status=='ok')].copy()
R['event_id']=R.event_id.astype(str)
nt=N.groupby('event_id').t.apply(np.array).to_dict()
def linked(r):
    a=nt.get(r.event_id); 
    return bool(a is not None and ((a>r.t_pre-1800)&(a<=r.t_post)).any())
R['news_linked']=[linked(r) for r in R.itertuples()]
rows=[]
for (src,smp,nl),d in R.groupby(['source','sample','news_linked']):
    rows.append(dict(source=src,sample=smp,news_linked=nl,n=len(d),caught_frac=round(d.caught.mean(),3),
       net_a_mean=round(d.net_a.mean(),4),net_b_mean=round(d.net_b.mean(),4),net_a_pos=round((d.net_a>0).mean(),3),gross_a_mean=round(d.gross_a.mean(),4)))
A=pd.DataFrame(rows); print(A.to_string(),flush=True); A.to_csv('E3_news_linked_moves.csv',index=False)
# B) players ruled out/doubtful: Kalshi prop quotes around first_seen
O=N[N.new_status.isin(['out','doubtful'])&N.sport.isin(['nba','nfl','nhl'])].copy()
keys=set(zip(O.event_id,O.pn))
parts=[]
for f in sorted(glob.glob('cache/ladder_*.parquet')):
    d=pd.read_parquet(f,columns=['event_id','player_norm','market','line','ticker','yes_bid','yes_ask','no_bid','no_ask','yes_ask_size','no_ask_size','fetched_at'])
    d=d[d.market.str.startswith('PROP')]
    m=[(e,p) in keys for e,p in zip(d.event_id.astype(str),d.player_norm.fillna(''))]
    d=d[m]
    if len(d): parts.append(d)
K=pd.concat(parts,ignore_index=True) if parts else pd.DataFrame()
print('ladder rows for news players',len(K),flush=True)
if len(K):
    K['t']=sec(K.fetched_at); K['event_id']=K.event_id.astype(str)
    out=[]
    Kg={k:v.sort_values('t') for k,v in K.groupby(['event_id','player_norm'])}
    for r in O.itertuples():
        s=Kg.get((r.event_id,r.pn))
        if s is None: continue
        pre=s[s.t<=r.t]; post=s[s.t>r.t]
        if not len(pre) or not len(post): continue
        tpre=pre.t.max(); pr=pre[pre.t==tpre]; 
        first=post[post.t==post.t.min()]
        lastpost=post.t.max()
        # per-ticker: NO ask cost at first post snapshot
        for tk,g in first.groupby('ticker'):
            if not(g.no_ask.iloc[0]>0 and g.no_ask.iloc[0]<1): continue
            out.append(dict(sport=r.sport,event_id=r.event_id,player=r.pn,status=r.new_status,market=g.market.iloc[0],ticker=tk,t_news=r.t,
              pre_age_min=(r.t-tpre)/60,first_post_age_min=(post.t.min()-r.t)/60,last_quote_after_news_min=(lastpost-r.t)/60,
              yes_ask_pre=float(pr[pr.ticker==tk].yes_ask.iloc[0]) if (pr.ticker==tk).any() else np.nan,
              yes_bid_post=g.yes_bid.iloc[0],yes_ask_post=g.yes_ask.iloc[0],no_ask_post=g.no_ask.iloc[0],no_ask_size=g.no_ask_size.iloc[0],
              sample='OOS' if r.t>=pd.Timestamp('2026-12-01T00:00:00Z').timestamp() else 'IS'))
    Q=pd.DataFrame(out); Q.to_csv('E3_out_players_kalshi_quotes.csv',index=False)
    print('out/doubtful player-ticker obs',len(Q),flush=True)
    if len(Q):
        print(Q.groupby(['sample','sport','status']).agg(n=('ticker','size'),players=('player','nunique'),yes_ask_post_med=('yes_ask_post','median'),no_ask_post_med=('no_ask_post','median'),first_post_age_med=('first_post_age_min','median')).to_string())
