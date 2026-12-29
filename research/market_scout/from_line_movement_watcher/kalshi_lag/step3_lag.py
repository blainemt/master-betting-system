"""E3: Kalshi lag vs sportsbooks after sharp book moves. Read-only on caches built from snapshots.db."""
import sys,glob,json,math
sys.path.insert(0,'/workspace/master-betting')
import numpy as np, pandas as pd
from models.harness import norm_name
from decimal import Decimal, ROUND_CEILING
def fee(p):  # models/lab/kalshi_alt.py:12-15 ; docs/PREDICTION_MARKETS.md:27
    p=Decimal(str(round(p,4)))
    return float((Decimal('0.07')*p*(1-p)*100).to_integral_value(rounding=ROUND_CEILING)/100)
THR=float(sys.argv[1]) if len(sys.argv)>1 else 0.03
MAXW=60*60
OOS_START=pd.Timestamp('2026-12-01T00:00:00Z').timestamp()
def amer_to_p(a):
    a=a.astype(float); a=np.where(a==0,np.nan,a); return np.where(a<0,-a/(-a+100),100/(a+100))
# ---- books
parts=[]
for f in sorted(glob.glob('cache/lines_*.parquet')):
    d=pd.read_parquet(f,columns=['source','league','event_id','market','player','selection','line','price','fetched_at'])
    d=d[d.source.isin(['Pinnacle','FanDuel','Bovada'])&d.market.str.startswith('PROP')&d.selection.isin(['over','under'])&d.price.notna()&d.player.notna()]
    parts.append(d)
B=pd.concat(parts,ignore_index=True); del parts
B['t']=(pd.to_datetime(B.fetched_at,utc=True,format='ISO8601')-pd.Timestamp('1970-01-01',tz='UTC'))/pd.Timedelta('1s')
B['pn']=B.player.map(norm_name)
B['p']=amer_to_p(B.price.values)
B=B[(B.line*2%2==1)]  # x.5 lines only
keycols=['source','league','event_id','market','pn','line','t']
o=B[B.selection=='over'].groupby(keycols,as_index=False).p.last().rename(columns={'p':'po'})
u=B[B.selection=='under'].groupby(keycols,as_index=False).p.last().rename(columns={'p':'pu'})
P=o.merge(u,on=keycols); del B,o,u
P['pf']=P.po/(P.po+P.pu)
P=P.sort_values(['source','event_id','pn','market','line','t']).reset_index(drop=True)
g=['source','event_id','pn','market','line']
same=(P[g]==P[g].shift()).all(axis=1)
P['t_pre']=P.t.shift(); P['p_pre']=P.pf.shift()
P=P[same].copy(); P['dp']=P.pf-P.p_pre; P['w']=P.t-P.t_pre
P=P[(P.w>0)&(P.w<=MAXW)]
mv=P[P.dp.abs()>=THR].copy(); mv['grp']='move'
rng=np.random.default_rng(7)
ctl=P[P.dp.abs()<0.01]
ctl=ctl.sample(n=min(len(ctl),5*len(mv)),random_state=7).copy(); ctl['grp']='control'
E=pd.concat([mv,ctl],ignore_index=True)
E['key']=E.event_id.astype(str)+'|'+E.pn+'|'+E.market+'|'+E.line.astype(str)
print('book moves',len(mv),'controls',len(ctl),flush=True)
print(mv.groupby(['source','league']).size(),flush=True)
# ---- ladder, only needed keys
need=set(E.key)
parts=[]
for f in sorted(glob.glob('cache/ladder_*.parquet')):
    d=pd.read_parquet(f); d=d[d.market.str.startswith('PROP')]
    d['key']=d.event_id.astype(str)+'|'+d.player_norm.fillna('').astype(str)+'|'+d.market+'|'+d.line.astype(str)
    d=d[d.key.isin(need)]
    parts.append(d[['key','fetched_at','yes_bid','yes_ask','no_bid','no_ask','yes_bid_size','yes_ask_size','no_bid_size','no_ask_size']])
K=pd.concat(parts,ignore_index=True); del parts
K['t']=(pd.to_datetime(K.fetched_at,utc=True,format='ISO8601')-pd.Timestamp('1970-01-01',tz='UTC'))/pd.Timedelta('1s')
K=K.sort_values(['key','t']).drop_duplicates(['key','t'])
print('ladder rows matched',len(K),'keys',K.key.nunique(),flush=True)
ser={k:v for k,v in K.groupby('key')}
rows=[]
for r in E.itertuples(index=False):
    s=ser.get(r.key)
    if s is None: continue
    t=s.t.values
    i0=np.searchsorted(t,r.t_pre,side='right')-1
    out=dict(grp=r.grp,source=r.source,league=r.league,event_id=r.event_id,pn=r.pn,market=r.market,line=r.line,t_pre=r.t_pre,t_post=r.t,p_pre=r.p_pre,p_post=r.pf,dp=r.dp,w=r.w)
    if i0<0 or r.t_pre-t[i0]>MAXW: out['status']='no_kalshi_baseline'; rows.append(out); continue
    yb=s.yes_bid.values; ya=s.yes_ask.values
    ok0=yb[i0]>0 and ya[i0]>0
    if not ok0: out['status']='baseline_no_two_sided_quote'; rows.append(out); continue
    mid=lambda j:(yb[j]+ya[j])/2 if (yb[j]>0 and ya[j]>0) else np.nan
    m0=mid(i0); out['k_mid0']=m0; out['k_age0_s']=r.t_pre-t[i0]
    sgn=np.sign(r.dp); need_move=0.5*abs(r.dp)
    jend=np.searchsorted(t,r.t+3*3600,side='right')
    caught=None
    for j in range(i0+1,jend):
        mj=mid(j)
        if not np.isnan(mj) and np.sign(mj-m0)==sgn and abs(mj-m0)>=need_move: caught=j; break
    nafter=int((t[i0+1:jend]>r.t).sum()); out['k_snaps_after_post']=nafter
    out['k_mid_move_last']=(mid(jend-1)-m0) if jend-1>i0 else np.nan
    if caught is not None:
        out['caught']=1; out['t_caught']=t[caught]; out['lag_obs_s']=t[caught]-r.t
        out['lag_lo_s']=t[caught-1]-r.t; out['lag_hi_s']=t[caught]-r.t_pre
        out['k_first_before_post']=int(t[caught]<=r.t)
    else:
        out['caught']=0; out['follow_s']=(t[jend-1]-r.t) if jend-1>i0 else np.nan
    # edge (a) stale upper bound: last kalshi quote <= t_post ; (b) first kalshi quote > t_post
    side_yes=r.dp>0
    fair=r.pf if side_yes else 1-r.pf
    ja=np.searchsorted(t,r.t,side='right')-1
    jb=ja+1
    for tag,j in (('a',ja),('b',jb)):
        if j<0 or j>=len(t): continue
        ask=(s.yes_ask.values if side_yes else s.no_ask.values)[j]
        sz=(s.yes_ask_size.values if side_yes else s.no_ask_size.values)[j]
        if not(ask>0 and ask<1): continue
        out[f'ask_{tag}']=ask; out[f'size_{tag}']=sz; out[f'age_{tag}_s']=abs(t[j]-r.t)
        out[f'fair']=fair; out[f'gross_{tag}']=fair-ask; out[f'fee_{tag}']=fee(ask); out[f'net_{tag}']=fair-ask-fee(ask)
    out['status']='ok'; rows.append(out)
R=pd.DataFrame(rows)
R['sample']=np.where(R.t_post>=OOS_START,'OOS','IS')
R.to_csv(f'E3_events_thr{int(THR*100)}.csv',index=False)
print(R.groupby(['grp','sample','status']).size(),flush=True)
