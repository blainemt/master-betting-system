#!/usr/bin/env python3
"""AFL-15 research/paper only. No data after 2026-12-26."""
import os,sys,json,math,argparse,collections,warnings,time,gc,re,hashlib,itertools
from pathlib import Path
from functools import lru_cache
import numpy as np,pandas as pd,pyarrow as pa,pyarrow.parquet as pq
from scipy import stats
warnings.filterwarnings('ignore')

IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'))
OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'));OUT.mkdir(parents=True,exist_ok=True)
MAX='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
NONSHADOW=['NBA','NFL','NHL','NCAAF','MLB']
SIG={'NFL':{'Total':13.5,'Spread':13.5},'NBA':{'Total':18.,'Spread':12.},
 'NHL':{'Total':2.3,'Spread':2.3},'NCAAF':{'Total':16.,'Spread':16.},
 'NCAAB':{'Total':16.,'Spread':11.},'MLB':{'Total':4.5,'Spread':4.4}}
SHARP=['pinnacle','circasports','circa','bookmaker','bookmakereu','betonlineag','lowvig']
SOFT=['draftkings','fanduel','betmgm','williamhill_us','caesars','fanatics','betrivers','espnbet']
SOFT_EXT=SOFT+['bovada']
ANCHORS={'default':SHARP,'pinnacle':['pinnacle'],'circa':['circasports','circa'],
 'bookmaker':['bookmaker','bookmakereu'],'lowvig':['lowvig'],'betonline':['betonlineag'],'sharp_median':SHARP}
LEDGER=[];CACHE={};SHARD=-1;CHECKS={}

def find(n):
 h=sorted(IN.rglob(n))
 if not h:raise FileNotFoundError(n)
 return h[0]

def clean(o):
 if isinstance(o,dict):return {str(k):clean(v) for k,v in o.items()}
 if isinstance(o,(list,tuple)):return [clean(v) for v in o]
 if isinstance(o,np.ndarray):return clean(o.tolist())
 if isinstance(o,np.integer):return int(o)
 if isinstance(o,np.bool_):return bool(o)
 if isinstance(o,(float,np.floating)):return float(o) if np.isfinite(o) else None
 if o is pd.NA or o is pd.NaT:return None
 return o

def dump(p,o):
 Path(p).write_text(json.dumps(clean(o),indent=2,allow_nan=False))

def data(n,cols=None):
 if n not in CACHE:
  d=pd.read_parquet(find(n),columns=cols)
  for c in ['game_date','slate_date_ticket','date_min','date_max']:
   if c in d:
    v=d[c].dropna().astype(str).str[:10]
    bad=int((v>='2026-12-27').sum())
    assert bad==0,(n,c,bad)
    CHECKS[n+':'+c]=dict(rows=len(d),max=str(v.max()) if len(v) else None,rows_ge_2026_12_27=bad)
  if 'game_date' in d:d['game_date']=d.game_date.astype(str).str[:10]
  if 'sport' in d:
   assert set(d.sport.dropna().astype(str))<=set(CORE),(n,set(d.sport.dropna()))
  CACHE[n]=d.reset_index(drop=True)
 return CACHE[n]

def ep(s):
 t=pd.to_datetime(pd.Series(s).reset_index(drop=True),utc=True,errors='coerce',format='mixed')
 return (t-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds().to_numpy(float)

def sigma(sp,mk):return SIG.get(sp,{}).get(mk,10.)

def shift(p,sp,mk,a,b):
 p=np.asarray(p,float);a=np.asarray(a,float);b=np.asarray(b,float)
 if mk=='ML':return np.clip(p,1e-5,1-1e-5)+0*a+0*b
 adv=(a-b) if mk=='Total' else (b-a)
 out=stats.norm.cdf(stats.norm.ppf(np.clip(p,1e-5,1-1e-5))+adv/sigma(sp,mk))
 out=np.where(np.isclose(a,b),p,out)
 return np.where(np.isfinite(p)&np.isfinite(a)&np.isfinite(b),out,np.nan)

def vshift(D,p,a,b,mkcol='market'):
 out=np.full(len(D),np.nan)
 p=np.asarray(p,float);a=np.asarray(a,float);b=np.asarray(b,float)
 for (sp,mk),ix in D.groupby(['sport',mkcol],sort=False,observed=True).indices.items():
  out[ix]=shift(p[ix],str(sp),str(mk),a[ix],b[ix])
 return out

def cluster(effect,inf,labels):
 codes,uni=pd.factorize(pd.Series(labels).astype(str),sort=False)
 g=len(uni)
 if len(inf)<3 or g<2:return None,None
 sums=np.bincount(codes,weights=np.asarray(inf,float),minlength=g)
 se=math.sqrt(float((sums**2).sum())*g/(g-1))
 if se<=1e-14:return None,None
 t=float(effect/se)
 return t,float(2*stats.t.sf(abs(t),g-1))

def meanstats(D,col):
 if D is None or not len(D) or col not in D:return dict(n=0,mean=None,t_game=None,t_date=None,p=None)
 y=pd.to_numeric(D[col],errors='coerce').to_numpy(float)
 ok=np.isfinite(y);d=D.loc[ok];y=y[ok]
 if not len(y):return dict(n=0,mean=None,t_game=None,t_date=None,p=None)
 m=float(y.mean());inf=(y-m)/len(y)
 tg,pg=cluster(m,inf,d.game_key);td,pdate=cluster(m,inf,d.game_date)
 return dict(n=int(len(y)),mean=m,t_game=tg,t_date=td,p_game=pg,p_date=pdate,
   p=max(pg,pdate) if pg is not None and pdate is not None else None)

def record(D,track,family,label,sport='CORE5',market='All',primary=False,kind='strategy',col='profit',extra=None):
 D=D.reset_index(drop=True) if D is not None else pd.DataFrame()
 if len(D):
  assert int((D.game_date.astype(str)>='2026-12-27').sum())==0
  if col in D:D=D[np.isfinite(pd.to_numeric(D[col],errors='coerce').to_numpy(float))].reset_index(drop=True)
  else:D=D.iloc[:0]
 hyp=f'{family}|{label}'
 row=dict(version='AFL-15',track=track,shard=SHARD,family=family,hypothesis=hyp,
  testing_family='primary_preregistered' if primary else 'exploratory_diagnostic',
  sport=sport,market=market,kind=kind,primary=bool(primary),shadow=bool(sport=='NCAAB'),
  n=int(len(D)),games=0,dates=0,roi=None,effect=None,t_game=None,t_date=None,p_game=None,p_date=None,
  p_conservative=None,ex_top=None,lodo_min=None,lodo_max=None,first_half_roi=None,second_half_roi=None,
  hit_rate=None,profit=None,stake=None,clv_n=0,clv_pp=None,clv_t_game=None,clv_t_date=None,
  exec_clv_pp=None,line_clv=None,close_ev=None,max_game_date=None)
 if len(D):
  c=meanstats(D,col);y=D[col].to_numpy(float);n=len(y)
  row.update(games=int(D.game_key.nunique()),dates=int(D.game_date.nunique()),effect=c['mean'],
   t_game=c['t_game'],t_date=c['t_date'],p_game=c.get('p_game'),p_date=c.get('p_date'),
   p_conservative=c['p'],max_game_date=str(D.game_date.max()),
   shadow=bool(sport=='NCAAB' or ('sport' in D and (D.sport=='NCAAB').any())))
  if col=='profit':
   m=float(y.mean())
   payout=D.payout.to_numpy(float) if 'payout' in D else y+1
   top=int(np.nanargmax(payout));keep=np.ones(n,bool);keep[top]=False
   dates=sorted(D.game_date.unique())
   first=D.game_date.isin(dates[:len(dates)//2]).to_numpy()
   agg=D.groupby('game_date').profit.agg(['sum','size'])
   lodo=((y.sum()-agg['sum'])/(n-agg['size'])).replace([np.inf,-np.inf],np.nan).dropna()
   cl=meanstats(D,'clv')
   def avg(k,scale=1):
    if k not in D:return None
    v=pd.to_numeric(D[k],errors='coerce').to_numpy(float);v=v[np.isfinite(v)]
    return float(v.mean()*scale) if len(v) else None
   row.update(roi=m,ex_top=float(y[keep].mean()) if n>1 else None,
    lodo_min=float(lodo.min()) if len(lodo) else None,lodo_max=float(lodo.max()) if len(lodo) else None,
    first_half_roi=float(y[first].mean()) if first.any() else None,
    second_half_roi=float(y[~first].mean()) if (~first).any() else None,
    hit_rate=float((D.result==1).mean()) if 'result' in D else None,
    profit=float(y.sum()),stake=float(n),clv_n=cl['n'],clv_pp=None if cl['mean'] is None else 100*cl['mean'],
    clv_t_game=cl['t_game'],clv_t_date=cl['t_date'],exec_clv_pp=avg('exec_clv',100),
    line_clv=avg('line_clv'),close_ev=avg('close_ev'))
 if extra:row.update(extra)
 LEDGER.append(row)
 return row

def consensus(Q,keys=None):
 keys=keys or ['sport','gid','market']
 cols=list(dict.fromkeys(keys+['line','fair','t','u','book1','n_books']))
 if Q is None or not len(Q):return pd.DataFrame(columns=cols)
 Q=Q.copy()
 cnt=Q.groupby(keys+['line'],sort=False,observed=True).size().rename('cnt').reset_index()
 med=Q.groupby(keys,sort=False,observed=True).line.median().rename('med').reset_index()
 cnt=cnt.merge(med,on=keys,how='left')
 cnt['dist']=(cnt.line-cnt['med']).abs()
 cnt=cnt.sort_values(keys+['cnt','dist','line'],ascending=[True]*len(keys)+[False,True,True],kind='stable')
 chosen=cnt.drop_duplicates(keys)[keys+['line']]
 Z=Q.merge(chosen,on=keys+['line'],how='inner')
 m=Z.groupby(keys,sort=False,observed=True).agg(median_fair=('fair','median'),oldest_u=('u','min'),
   newest_t=('t','max'),oldest_t=('t','min')).reset_index()
 Z=Z.merge(m,on=keys,how='left')
 Z['_d']=(Z.fair-Z.median_fair).abs()
 a=Z.sort_values(keys+['_d','bookmaker'],kind='stable').drop_duplicates(keys).copy()
 a['fair']=a.median_fair;a['book1']=a.bookmaker
 # Conservative timestamps for a median anchor: use the oldest contributing update.
 a['u']=a.oldest_u
 nb=Q.groupby(keys,sort=False,observed=True).bookmaker.nunique().rename('n_books').reset_index()
 a=a.merge(nb,on=keys,how='left')
 return a[cols].reset_index(drop=True)

def anchor(Q,name='default',keys=None):
 keys=keys or ['sport','gid','market']
 if Q is None or not len(Q):return consensus(Q,keys)
 if name!='default':return consensus(Q[Q.bookmaker.isin(ANCHORS[name])],keys)
 p=consensus(Q[Q.bookmaker=='pinnacle'],keys)
 other=Q[Q.bookmaker.isin(SHARP[1:])]
 if len(p) and len(other):
  pk=p[keys].drop_duplicates().copy();pk['_p']=1
  other=other.merge(pk,on=keys,how='left')
  other=other[other._p.isna()].drop(columns='_p')
 b=consensus(other,keys)
 return pd.concat([x for x in [p,b] if len(x)],ignore_index=True) if len(p) or len(b) else consensus(Q.iloc[:0],keys)

def normalize(d):
 d=d.copy()
 for c in ['sport','gid','game_key','game_date','event_id','market','phase','bookmaker','source']:
  if c in d:d[c]=d[c].astype(str)
 for c in ['line','p1','p2','t','u','fair','start','canonical_start']:
  if c in d:d[c]=pd.to_numeric(d[c],errors='coerce').astype(float)
 return d

def history():
 if 'H' not in CACHE:
  H=normalize(pd.read_parquet(find('history.parquet')))
  assert int((H.game_date>='2026-12-27').sum())==0
  assert set(H.sport)<=set(CORE)
  CHECKS['history.parquet:game_date']=dict(rows=len(H),max=str(H.game_date.max()),rows_ge_2026_12_27=0)
  CACHE['H']=H
 return CACHE['H']

def opening():
 if 'O' not in CACHE:
  B=normalize(data('books.parquet'))
  U=pd.read_parquet(find('updates.parquet'))
  assert int((U.game_date.astype(str)>='2026-12-27').sum())==0
  for c in ['sport','event_id','bookmaker','market']:U[c]=U[c].astype(str)
  B=B.merge(U[['sport','event_id','t','bookmaker','market','u']],on=['sport','event_id','t','bookmaker','market'],how='left')
  CACHE['O']=B
  CACHE.pop('books.parquet',None)
 return CACHE['O']

K3=['sport','gid','market']

def fresh_mask(D,w,soft_u='u',sharp_u='ref_u',soft_t='t',sharp_t='ref_t'):
 su=D[soft_u].to_numpy(float);ru=D[sharp_u].to_numpy(float)
 st=D[soft_t].to_numpy(float);rt=D[sharp_t].to_numpy(float)
 decision=np.fmax(st,rt)
 return (np.isfinite(su)&np.isfinite(ru)&np.isfinite(st)&np.isfinite(rt)&
   (np.abs(st-rt)<=w*60)&(np.abs(su-ru)<=w*60)&
   (su<=st)&(ru<=rt)&(decision-su<=w*60)&(decision-ru<=w*60))

def filter_fresh_quotes(Q,w):
 if w is None:return Q
 return Q[np.isfinite(Q.u)&np.isfinite(Q.t)&(Q.u<=Q.t)&((Q.t-Q.u)<=w*60)]

def candidates(sp,mk,phase='open_multi',anchor_name='default',w=10,mode='strict',soft=None,Q=None):
 key=('cand',sp,mk,phase,anchor_name,w,mode,tuple(soft or SOFT))
 if Q is None and key in CACHE:return CACHE[key]
 if Q is None:
  B=opening()
  U=B[(B.sport==sp)&(B.market==mk)&(B.phase==phase)].copy()
 else:U=Q.copy()
 if not len(U):return pd.DataFrame()
 soft=soft or SOFT
 if mode=='strict':U=filter_fresh_quotes(U,w)
 R=anchor(U,anchor_name)
 if not len(R):return pd.DataFrame()
 S=U[U.bookmaker.isin(soft)].copy()
 if not len(S):return pd.DataFrame()
 R=R[['sport','gid','market','line','fair','t','u','book1']].rename(columns={
  'line':'ref_line','fair':'ref_fair','t':'ref_t','u':'ref_u','book1':'ref_book'})
 S=S.merge(R,on=K3,how='inner')
 if mode=='strict':S=S[fresh_mask(S,w)].copy()
 elif mode=='snapshot':
  S=S[np.isfinite(S.t)&np.isfinite(S.ref_t)&((S.t-S.ref_t).abs()<=w*60)].copy()
 if not len(S):return pd.DataFrame()
 S=S[(S.t<S.canonical_start)&(S.ref_t<S.canonical_start)].copy() if mode!='baseline' else S
 if not len(S):return pd.DataFrame()

 # Pre-outcome anomaly checks.
 S['peer_fair']=np.nan;S['peer_n']=0
 peers=U[U.bookmaker.isin(SOFT)].copy()
 if len(peers):
  # Translate each peer to the sharp reference line, then compare in that common space.
  peers['peer_at_ref']=np.nan
  peers=peers.merge(R[['sport','gid','market','ref_line']],on=K3,how='inner')
  peers['peer_at_ref']=shift(peers.fair.to_numpy(float),sp,mk,peers.line.to_numpy(float),peers.ref_line.to_numpy(float))
  # Leave-one-book-out median.
  pm={}
  for g,z in peers.groupby('gid',sort=False):
   vals=z.peer_at_ref.to_numpy(float);bs=z.bookmaker.to_numpy()
   for j,b in enumerate(bs):
    other=vals[np.arange(len(vals))!=j]
    other=other[np.isfinite(other)]
    pm[(g,b)]=(float(np.median(other)) if len(other) else np.nan,len(other))
  pp=[pm.get((g,b),(np.nan,0)) for g,b in zip(S.gid,S.bookmaker)]
  S['peer_fair']=[x[0] for x in pp];S['peer_n']=[x[1] for x in pp]

 sh=U[U.bookmaker.isin(SHARP)].merge(R[['sport','gid','market','ref_line','ref_book']],on=K3,how='inner')
 disagreement={}
 if len(sh):
  sh['sf']=shift(sh.fair.to_numpy(float),sp,mk,sh.line.to_numpy(float),sh.ref_line.to_numpy(float))
  sh=sh[sh.bookmaker!=sh.ref_book]
  if anchor_name=='sharp_median':sh=sh.iloc[:0]
  if len(sh):disagreement=sh.groupby('gid').sf.median().to_dict()

 B=opening()
 C=B[(B.sport==sp)&(B.market==mk)&(B.phase=='close')]
 CC=consensus(C)
 CC=CC[['sport','gid','market','line','fair','t']].rename(columns={'line':'close_line','fair':'close_fair','t':'close_t'})
 S=S.merge(CC,on=K3,how='left')
 rp=shift(S.ref_fair.to_numpy(float),sp,mk,S.ref_line.to_numpy(float),S.line.to_numpy(float))
 sides=[]
 for first in [True,False]:
  z=S.copy();z['first']=first
  z['price']=z.p1 if first else z.p2
  z['book']=z.bookmaker
  z['sharp_p']=rp if first else 1-rp
  z['edge']=z.sharp_p-z.price
  lag=(z.ref_line-z.line) if mk=='Total' else ((z.line-z.ref_line) if mk=='Spread' else pd.Series(0.,index=z.index))
  z['line_lag']=lag if first else -lag
  z['open_line']=z.line;z['open_fair']=z.fair
  sides.append(z)
 Z=pd.concat(sides,ignore_index=True)
 soft_ref=shift(Z.fair.to_numpy(float),sp,mk,Z.line.to_numpy(float),Z.ref_line.to_numpy(float))
 other=Z.gid.map(disagreement).to_numpy(float)
 over=Z.p1+Z.p2-1
 Z['anomaly']=((Z.edge>.15)|(over<-.01)|(over>.15)|
   ((Z.line-Z.ref_line).abs()/sigma(sp,mk)>.35 if mk!='ML' else False)|
   ((Z.peer_n>=2)&((soft_ref-Z.peer_fair).abs()>.08))|
   (np.isfinite(other)&(np.abs(other-Z.ref_fair)>.08)))
 Z['anomaly']=Z['anomaly'].astype(bool)
 E=data('events.parquet')[['sport','gid','hs','away_score']].drop_duplicates(['sport','gid'])
 Z=Z.merge(E,on=['sport','gid'],how='inner')
 Z=settle(Z)
 dt=pd.to_datetime(Z.game_date)
 Z['season']=dt.dt.year if sp=='MLB' else np.where(dt.dt.month>=7,dt.dt.year,dt.dt.year-1)
 Z=Z[Z.season.between(2020,2026)].reset_index(drop=True)
 Z['lag_type']=np.select([np.isclose(Z.line_lag,0),np.isclose(Z.line_lag.abs(),.5),Z.line_lag.abs()>=1-1e-9],
   ['same_point','half_point','full_point_or_more'],default='other_fraction')
 # Distinguish favorable and unfavorable line differences.
 Z.loc[Z.line_lag< -1e-9,'lag_type']='unfavorable_'+Z.loc[Z.line_lag< -1e-9,'lag_type']
 if Q is None:
  # Keep cache bounded.
  if len([k for k in CACHE if isinstance(k,tuple) and k[0]=='cand'])>12:
   for k in list(CACHE):
    if isinstance(k,tuple) and k[0]=='cand':CACHE.pop(k)
  CACHE[key]=Z
 return Z

def settle(Z):
 Z=Z.copy().reset_index(drop=True)
 if not len(Z):return Z
 hs=Z.hs.to_numpy(float);aw=Z.away_score.to_numpy(float);line=Z.line.to_numpy(float);mk=Z.market.to_numpy()
 v=np.where(mk=='Total',hs+aw-line,np.where(mk=='Spread',hs-aw+line,hs-aw))
 f=Z['first'].to_numpy(bool);v=np.where(f,v,-v)
 price=Z.price.to_numpy(float)
 result=np.where(np.abs(v)<1e-9,0,np.where(v>0,1,-1))
 payout=np.where(result==1,1/price,np.where(result==0,1.,0.))
 Z['result']=result;Z['payout']=payout;Z['profit']=payout-1
 bad=Z.close_t.notna()&(Z.close_t<=Z.t)
 Z.loc[bad,['close_line','close_fair','close_t']]=np.nan
 cf=vshift(Z,Z.close_fair,Z.close_line,Z.line)
 of=vshift(Z,Z.open_fair,Z.open_line,Z.line)
 cf=np.where(f,cf,1-cf);of=np.where(f,of,1-of)
 Z['clv']=cf-of;Z['exec_clv']=cf-price;Z['close_ev']=cf/price-1
 diff=Z.close_line.to_numpy(float)-Z.line.to_numpy(float)
 lc=np.where(mk=='Total',diff,np.where(mk=='Spread',-diff,np.nan))
 Z['line_clv']=np.where(f,lc,-lc)
 ok=np.isfinite(hs)&np.isfinite(aw)&np.isfinite(price)&(price>0)
 return Z.loc[ok].reset_index(drop=True)

def pick(Z,th=.03,clean_only=False):
 if Z is None or not len(Z):return pd.DataFrame()
 z=Z[Z.edge>=th-1e-12]
 if clean_only:z=z[~z.anomaly]
 z=z.sort_values(['sport','gid','edge','book'],ascending=[True,True,False,True],kind='stable')
 return z.drop_duplicates(K3).reset_index(drop=True)

def cat(parts):
 parts=[p for p in parts if p is not None and len(p)]
 return pd.concat(parts,ignore_index=True) if parts else pd.DataFrame()

def delayed_quotes(sp,mk,anchor_name='default',w=10,delay=0,include_close=False,soft=None):
 """Build delayed-side quotes for each game at the first eligible later snapshot."""
 key=('delay',sp,mk,anchor_name,w,delay,include_close,tuple(soft or SOFT))
 if key in CACHE:return CACHE[key]
 H=history()
 h=H[(H.sport==sp)&(H.market==mk)].copy()
 if not include_close:h=h[h.before_close].copy()
 B=opening()
 o=B[(B.sport==sp)&(B.market==mk)&(B.phase=='open_multi')][['gid','t']].drop_duplicates('gid').rename(columns={'t':'signal_t'})
 h=h.merge(o,on='gid',how='inner')
 h=h[h.t>=h.signal_t+delay*60]
 h=h[h.t>h.signal_t]
 h=h.drop(columns=['close_t'],errors='ignore')
 if not len(h):
  CACHE[key]=pd.DataFrame();return CACHE[key]
 first=h.groupby('gid').t.transform('min')
 h=h[h.t==first].copy()
 # Use the same candidate construction, but retain snapshot availability even if quotes are stale.
 q=candidates(sp,mk,anchor_name=anchor_name,w=w,mode='strict',soft=soft,Q=h)
 if len(q):
  q=q.drop(columns=['signal_t'],errors='ignore').merge(o,on='gid',how='left')
 # Also retain raw delayed soft quotes for unconditional delayed-fill diagnostics.
 raw=h[h.bookmaker.isin(soft or SOFT)].copy()
 CACHE[key]=(q,raw)
 if len([k for k in CACHE if isinstance(k,tuple) and k[0]=='delay'])>8:
  for k in list(CACHE):
   if isinstance(k,tuple) and k[0]=='delay' and k!=key:
    CACHE.pop(k);break
 return CACHE[key]

def delayed(S,sp,mk,th=.03,anchor_name='default',w=10,delay=0,include_close=False,conditional=True,soft=None):
 if S is None or not len(S):return pd.DataFrame(),dict(signals=0,observed=0,filled=0,fill_rate=None,observed_rate=None)
 dq=delayed_quotes(sp,mk,anchor_name,w,delay,include_close,soft)
 if not isinstance(dq,tuple):return pd.DataFrame(),dict(signals=len(S),observed=0,filled=0,fill_rate=0.,observed_rate=0.)
 q,raw=dq
 keys=['sport','gid','market','book','first']
 rr=[]
 for first in [True,False]:
  z=raw.copy();z['book']=z.bookmaker;z['first']=first;z['price']=z.p1 if first else z.p2
  rr.append(z)
 R=cat(rr)
 observed=0
 U=pd.DataFrame()
 if len(R):
  base=S[keys+['t','price','line','edge']].rename(columns={'t':'initial_t','price':'initial_price','line':'initial_line','edge':'initial_edge'})
  U=R.merge(base,on=keys,how='inner')
  observed=len(U)
 if conditional:
  if len(q):
   base=S[keys+['t','price','line','edge']].rename(columns={'t':'initial_t','price':'initial_price','line':'initial_line','edge':'initial_edge'})
   D=q.merge(base,on=keys,how='inner')
   D=D[(D.edge>=th-1e-12)&(~D.anomaly)].copy()
  else:D=pd.DataFrame()
 else:
  D=U.copy()
  if len(D):
   B=opening()
   C=consensus(B[(B.sport==sp)&(B.market==mk)&(B.phase=='close')])
   C=C[K3+['line','fair','t']].rename(columns={'line':'close_line','fair':'close_fair','t':'close_t'})
   D=D.drop(columns=['close_t','close_line','close_fair'],errors='ignore')
   D=D.merge(C,on=K3,how='left')
   D['open_line']=D.line;D['open_fair']=D.fair
   E=data('events.parquet')[['sport','gid','hs','away_score']].drop_duplicates(['sport','gid'])
   D=settle(D.merge(E,on=['sport','gid'],how='inner'))
 if len(D):
  assert (D.t>D.initial_t).all()
  assert (D.t<D.canonical_start).all()
  D['delay_min']=(D.t-D.initial_t)/60
  initial=S[keys+['profit']].rename(columns={'profit':'initial_profit'})
  D=D.merge(initial,on=keys,how='left')
 info=dict(signals=int(len(S)),observed=int(observed),filled=int(len(D)),
   observed_rate=float(observed/len(S)),fill_rate=float(len(D)/len(S)),
   median_delay_min=float(D.delay_min.median()) if len(D) else None,
   initial_roi_on_filled=float(D.initial_profit.mean()) if len(D) else None)
 return D.reset_index(drop=True),info

def pool_pick(sports,mk,th=.03,anchor_name='default',w=10,mode='strict',clean_only=False,soft=None):
 return cat([pick(candidates(sp,mk,anchor_name=anchor_name,w=w,mode=mode,soft=soft),th,clean_only) for sp in sports])

def pool_delay(S,th=.03,anchor_name='default',w=10,delay=0,include_close=False,conditional=True,soft=None):
 if S is None or not len(S):return pd.DataFrame(),dict(signals=0,observed=0,filled=0,fill_rate=None,observed_rate=None)
 parts=[];infos=[]
 for (sp,mk),z in S.groupby(['sport','market'],sort=False):
  d,i=delayed(z,sp,mk,th,anchor_name,w,delay,include_close,conditional,soft)
  parts.append(d);infos.append(i)
 D=cat(parts);n=sum(i['signals'] for i in infos);ob=sum(i['observed'] for i in infos)
 return D,dict(signals=n,observed=ob,filled=len(D),observed_rate=ob/n if n else None,fill_rate=len(D)/n if n else None,
  median_delay_min=float(D.delay_min.median()) if len(D) else None,
  initial_roi_on_filled=float(D.initial_profit.mean()) if len(D) else None)

def sport_label(sports):
 return sports[0] if len(sports)==1 else ('CORE5' if list(sports)==NONSHADOW else '+'.join(sports))

def track1(s):
 markets=['Total','Spread','ML']
 if s in [0,1,2,3,4]:
  sp=['NBA','NFL','NHL','NCAAF','NCAAB'][s]
  coverage={}
  B=opening()
  for mk in markets:
   u=B[(B.sport==sp)&(B.market==mk)&(B.phase=='open_multi')]
   coverage[mk]=dict(rows=len(u),with_update=int(u.u.notna().sum()),
      update_age_median_min=float(((u.t-u.u)/60).median()) if u.u.notna().any() else None)
   base=candidates(sp,mk,w=None,mode='baseline')
   for th in [.02,.03,.04]:
    record(pick(base,th),'T1',f'T1|{sp}|{mk}|baseline',f'edge>={th:.2f}',sp,mk)
   for w in [2,5,10,30]:
    Z=candidates(sp,mk,w=w,mode='strict')
    for th in [.02,.03,.04]:
     record(pick(Z,th),'T1',f'T1|{sp}|{mk}|strict_fresh_{w}m',f'edge>={th:.2f}',sp,mk)
     record(pick(Z,th,True),'T1',f'T1|{sp}|{mk}|strict_fresh_{w}m_clean',f'edge>={th:.2f}',sp,mk)
    if len(base):
     # Fixed AFL-14 selections, retaining only those whose original quotes satisfy freshness.
     for th in [.03]:
      p=pick(base,th)
      if len(p):
       record(p[fresh_mask(p,w)],'T1',f'T1|{sp}|{mk}|baseline_retained_fresh_{w}m',f'edge>={th:.2f}',sp,mk)
   if len(base):
    p=pick(base,.03)
    if len(p):
     record(p[~fresh_mask(p,10)],'T1',f'T1|{sp}|{mk}|stale_or_missing', 'edge>=0.03',sp,mk)
     record(p[p.anomaly],'T1',f'T1|{sp}|{mk}|anomalous','edge>=0.03',sp,mk)
  return dict(coverage=coverage)

 if s in [5,6,7]:
  mk=markets[s-5];infos={}
  sports=NONSHADOW
  for th in [.02,.03,.04]:
   S=pool_pick(sports,mk,th,w=10,clean_only=True)
   record(S,'T1',f'T1|CORE5|{mk}|clean_initial',f'edge>={th:.2f}','CORE5',mk)
   for name,delay,inc in [('next',0,False),('15m',15,False),('30m',30,False),('60m',60,False),('next_including_close',0,True)]:
    for conditional in [True,False]:
     D,i=pool_delay(S,th,delay=delay,include_close=inc,conditional=conditional)
     typ='remaining_edge' if conditional else 'unconditional'
     lab=f'{name}|{typ}|edge>={th:.2f}'
     record(D,'T1',f'T1|CORE5|{mk}|delayed',lab,'CORE5',mk,extra=i)
     infos[lab]=i
  # Baseline AFL-14 signal delayed execution, to show how much of the original lead survives.
  S=pool_pick(sports,mk,.03,w=None,mode='baseline')
  for name,delay,inc in [('next',0,False),('next_including_close',0,True)]:
   D,i=pool_delay(S,.03,delay=delay,include_close=inc,conditional=False)
   record(D,'T1',f'T1|CORE5|{mk}|baseline_delayed',f'{name}|unconditional|edge>=0.03','CORE5',mk,extra=i)
  return dict(delayed=infos)

 if s==8:
  for sp in [None]+NONSHADOW+['NCAAB']:
   sports=NONSHADOW if sp is None else [sp];label=sport_label(sports)
   for mk in markets:
    for mode in ['baseline','strict']:
     Zs=[]
     for x in sports:
      Zs.append(candidates(x,mk,w=None if mode=='baseline' else 10,mode=mode))
     for th in [.02,.03]:
      S=cat([pick(z,th,mode=='strict') for z in Zs])
      if not len(S):continue
      for lag in ['same_point','half_point','full_point_or_more','unfavorable_half_point','unfavorable_full_point_or_more','other_fraction','unfavorable_other_fraction']:
       z=S[S.lag_type==lag]
       if len(z) or (sp is None and lag in ['same_point','half_point','full_point_or_more']):
        record(z,'T1',f'T1|{label}|{mk}|{mode}_line_lag',f'{lag}|edge>={th:.2f}',label,mk)
  return {}

 if s==9:
  # Pooled freshness and snapshot-only comparison.
  for mk in markets:
   base=pool_pick(NONSHADOW,mk,.03,w=None,mode='baseline')
   for th in [.02,.03,.04]:
    b=pool_pick(NONSHADOW,mk,th,w=None,mode='baseline')
    record(b,'T1',f'T1|CORE5|{mk}|baseline',f'edge>={th:.2f}','CORE5',mk)
    if len(b):
     record(b[~fresh_mask(b,10)],'T1',f'T1|CORE5|{mk}|stale_or_missing',f'edge>={th:.2f}','CORE5',mk)
     record(b[b.anomaly],'T1',f'T1|CORE5|{mk}|anomalous',f'edge>={th:.2f}','CORE5',mk)
    for w in [2,5,10,30]:
     record(pool_pick(NONSHADOW,mk,th,w=w),'T1',f'T1|CORE5|{mk}|strict_fresh_{w}m',f'edge>={th:.2f}','CORE5',mk)
     record(pool_pick(NONSHADOW,mk,th,w=w,clean_only=True),'T1',f'T1|CORE5|{mk}|strict_fresh_{w}m_clean',f'edge>={th:.2f}','CORE5',mk)
     if len(b):
      snap=np.isfinite(b.t)&np.isfinite(b.ref_t)&((b.t-b.ref_t).abs()<=w*60)
      record(b[snap],'T1',f'T1|CORE5|{mk}|snapshot_only_{w}m',f'edge>={th:.2f}','CORE5',mk)
  return {}

 if s in [10,11]:
  markets2=['Total'] if s==10 else ['Spread','ML']
  for mk in markets2:
   for mode in ['baseline','strict']:
    Z={sp:candidates(sp,mk,w=None if mode=='baseline' else 10,mode=mode,soft=SOFT_EXT) for sp in NONSHADOW}
    for th in ([.02,.03,.04] if mode=='strict' else [.03]):
     original={sp:candidates(sp,mk,w=None if mode=='baseline' else 10,mode=mode) for sp in NONSHADOW}
     for bk in SOFT_EXT:
      z=cat([pick(v[v.book==bk],th,mode=='strict') for v in Z.values() if len(v)])
      record(z,'T1',f'T1|CORE5|{mk}|{mode}_soft_book',f'{bk}|edge>={th:.2f}','CORE5',mk)
     for bk in SOFT:
      z=cat([pick(v[v.book!=bk],th,mode=='strict') for v in original.values() if len(v)])
      record(z,'T1',f'T1|CORE5|{mk}|{mode}_leave_one_soft_out',f'without_{bk}|edge>={th:.2f}','CORE5',mk)
     ext=cat([pick(v,th,mode=='strict') for v in Z.values() if len(v)])
     record(ext,'T1',f'T1|CORE5|{mk}|{mode}_including_bovada',f'edge>={th:.2f}','CORE5',mk)
  return {}

 if s==12:
  availability={}
  B=opening()
  for a in ANCHORS:
   availability[a]=int(((B.phase=='open_multi')&B.bookmaker.isin(ANCHORS[a])).sum())
   for mk in markets:
    for th in [.02,.03,.04]:
     S=pool_pick(NONSHADOW,mk,th,anchor_name=a,w=10,clean_only=True)
     record(S,'T1',f'T1|CORE5|{mk}|anchor_{a}',f'edge>={th:.2f}','CORE5',mk)
    S=pool_pick(NONSHADOW+['NCAAB'],mk,.03,anchor_name=a,w=10,clean_only=True)
    if len(S):
     for sp,z in S.groupby('sport'):
      record(z,'T1',f'T1|{sp}|{mk}|anchor_{a}','edge>=0.03',sp,mk)
  return dict(anchor_quote_rows=availability)

 if s==13:
  for mk in markets:
   for mode in ['baseline','strict']:
    for th in [.02,.03]:
     S=pool_pick(NONSHADOW,mk,th,w=None if mode=='baseline' else 10,mode=mode,clean_only=mode=='strict')
     for season in range(2020,2027):
      z=S[S.season==season] if len(S) else S
      record(z,'T1',f'T1|CORE5|{mk}|{mode}_season',f'{season}|edge>={th:.2f}','CORE5',mk)
     if len(S):
      for (sp,season),z in S.groupby(['sport','season']):
       record(z,'T1',f'T1|{sp}|{mk}|{mode}_season',f'{season}|edge>={th:.2f}',sp,mk)
      for bk in SOFT:
       z=S[S.book!=bk]
       # Fixed-selection removal complements the reselected leave-one-book-out test.
       record(z,'T1',f'T1|CORE5|{mk}|{mode}_fixed_remove_book',f'without_{bk}|edge>={th:.2f}','CORE5',mk)
  return {}
 raise ValueError(s)

def track2(s):
 pre=json.load(open(find('preregistration.json')))
 hs=pre['primary_hypotheses']
 assert len(hs)<=12
 idx=s-14
 pairs=list(dict.fromkeys((h['market'],h['edge']) for h in hs))
 mk,th=pairs[idx]
 S=pool_pick(NONSHADOW,mk,th,w=10,clean_only=True)
 out=[]
 for h in hs:
  if h['market']!=mk or h['edge']!=th:continue
  if h['execution']=='contemporaneous':D=S;extra={}
  else:D,extra=pool_delay(S,th)
  label=f"{h['id']}|{mk}|edge>={th:.2f}|{h['execution']}"
  r=record(D,'T2','PRIMARY',label,'CORE5',mk,primary=True,extra=dict(primary_id=h['id'],**extra))
  out.append(r['hypothesis'])
  # Later chronological subset is exploratory and separately logged.
  later=D[D.season>=2025] if len(D) else D
  if len(D) and 'season' not in D:
   dt=pd.to_datetime(D.game_date);later=D[np.where(dt.dt.month>=7,dt.dt.year,dt.dt.year-1)>=2025]
  record(later,'T2','T2|later_seasons',label,'CORE5',mk)
  if len(D):
   cols=[c for c in ['sport','gid','game_key','game_date','market','book','first','line','price','t','u','ref_book','ref_t','ref_u','edge','profit','payout','result','clv','exec_clv','close_ev'] if c in D]
   D[cols].to_parquet(OUT/f"{h['id']}_bets.parquet",index=False,compression='zstd')
 return dict(primary=out)

PROPS=['Receiving','REB','Rushing','PTS','3PM','AST','NHL Points','Passing','Player']

def ticket_data():
 if 'tickets_built' in CACHE:return CACHE['tickets_built']
 L=data('ticket_legs.parquet').copy()
 T=data('tickets.parquet').copy()
 P=data('ticket_times.parquet')[['combo','placed_t']]
 M=data('ticket_preplacement.parquet')
 L['side']=L.side.astype(str).str.lower()
 L['game_key']=L.sport.astype(str)+':'+L.game.astype(str)
 L=L.merge(P,on='combo',how='left')
 if len(M):L=L.merge(M,on=['combo','market_ticker','side'],how='left')
 else:L['injury']=None;L['ticket_quote_t']=np.nan;L['live']=False
 C=data('canonical_tipoff_utc.parquet')
 L=L.merge(C[['sport','game_key','canonical_tip']],on=['sport','game_key'],how='left')
 # Canonical AFL-13 coverage ends Dec 25. For otherwise unmatched ticket games,
 # use the earliest recorded sportsbook start from the staged AFL-14 events.
 M0=game_mapping()
 E0=data('events.parquet')[['sport','gid','start']].copy()
 E0['gid']=E0.gid.astype(str)
 E0=E0.groupby(['sport','gid'],as_index=False).start.min()
 M0=M0.merge(E0,on=['sport','gid'],how='left')
 fallback={(r.sport,r.game_key):r.start for r in M0.itertuples() if pd.notna(r.start)}
 fb=pd.Series([fallback.get((sp,g),np.nan) for sp,g in zip(L.sport,L.game_key)],index=L.index,dtype=float)
 L['tipoff_source']=np.where(L.canonical_tip.notna(),'canonical',np.where(fb.notna(),'sportsbook_start_fallback','missing'))
 L['canonical_tip']=L.canonical_tip.fillna(fb)
 L['ticker']=L.market_ticker.astype(str)
 def fam(r):
  s=str(r.series).upper()
  if 'TEAMTOTAL' in s:return 'TeamTotal'
  if s.endswith('TOTAL'):return 'Total'
  if 'SPREAD' in s:return 'Spread'
  if s.endswith('GAME'):return 'ML'
  if bool(r.is_prop):return 'Player'
  return 'Other'
 L['family']=[fam(r) for r in L.itertuples()]
 L['leg_type']=np.where(L.is_prop.astype(bool),np.where(L.side=='yes','player_yes','player_no'),
                  np.where(L.family.isin(['ML','Spread','TeamTotal']),'game_team','game_total'))
 L['hit']=np.where(L.outcome=='hit',1.,np.where(L.outcome=='miss',0.,np.nan))
 live=L.leg_live_placement.fillna(False).astype(bool)|L.live.fillna(False).astype(bool)|L.timing.eq('in_game')
 after=L.placed_t.notna()&L.canonical_tip.notna()&(L.placed_t>=L.canonical_tip)
 L['pregame']=~live&~after&(L.placed_t.notna()&L.canonical_tip.notna() | L.timing.eq('pregame'))
 L['t']=L.placed_t
 L['player']=np.where(L.is_prop.astype(bool),L.pcode.astype(str),'')
 # Derive player code from ticker when missing.
 miss=L.is_prop.astype(bool)&L.pcode.isna()
 L.loc[miss,'player']=[x.split('-')[2] if len(x.split('-'))>=3 else '' for x in L.loc[miss,'ticker']]
 T=T.merge(P,on='combo',how='left')
 T['game_date']=T.date_max.astype(str)
 CACHE['tickets_built']=(L,T)
 return L,T

def game_mapping():
 if 'mapping' in CACHE:return CACHE['mapping']
 E=data('events.parquet').copy()
 for c in ['sport','gid','event_id']:E[c]=E[c].astype(str)
 A=json.load(open(find('team_aliases.json')));alias=A['alias'];abbr=A['abbr']
 @lru_cache(maxsize=None)
 def codes(sp,c):
  out=set()
  if sp in ['NBA','NHL','NFL','MLB']:
   out.add(str(c))
   for name,v in alias.get(sp,{}).items():
    if v==c and len(name)<=4 and ' ' not in name:out.add(name.upper())
  elif sp in abbr:
   v=abbr[sp].get(c)
   if v:out.add(str(v).upper())
  return tuple(sorted(x for x in out if x))
 idx=collections.defaultdict(list)
 for i,r in E.iterrows():
  ds={str(r.game_date)}
  if pd.notna(r.start):
   for tz in ['America/New_York','America/Los_Angeles']:
    ds.add(pd.Timestamp(float(r.start),unit='s',tz='UTC').tz_convert(tz).strftime('%Y-%m-%d'))
  for d in ds:idx[(r.sport,d)].append(i)
 C=data('canonical_tipoff_utc.parquet')
 L=data('ticket_legs.parquet')[['sport','game','game_date']].copy()
 L['game_key']=L.sport.astype(str)+':'+L.game.astype(str)
 G=pd.concat([C[['sport','game_key','game_date']],L[['sport','game_key','game_date']]],ignore_index=True).drop_duplicates(['sport','game_key'])
 rows=[]
 for r in G.itertuples():
  if ':' not in str(r.game_key):continue
  suffix=str(r.game_key).split(':',1)[1]
  m=re.match(r'^(\d{2}[A-Z]{3}\d{2})(\d{4})?(.+)$',suffix)
  if not m:continue
  try:dd=pd.to_datetime(m.group(1),format='%y%b%d').strftime('%Y-%m-%d')
  except Exception:continue
  teams=m.group(3);hits=set()
  for day in dict.fromkeys([dd,str(r.game_date)]):
   for i in idx.get((r.sport,day),[]):
    e=E.loc[i]
    if any(teams==a+h for a in codes(r.sport,e.away) for h in codes(r.sport,e.home)):
     hits.add(str(e.gid))
  if len(hits)==1:rows.append(dict(sport=r.sport,game_key=r.game_key,gid=next(iter(hits))))
 M=pd.DataFrame(rows,columns=['sport','game_key','gid'])
 K=data('kalshi.parquet')[['sport','game_key','gid']].drop_duplicates(['sport','game_key']).copy()
 K['gid']=K.gid.astype(str)
 M=pd.concat([K,M],ignore_index=True).drop_duplicates(['sport','game_key'])
 CACHE['mapping']=M
 return M

def sb_timeline():
 if 'timeline' in CACHE:return CACHE['timeline']
 B=opening()
 b=B[(B.game_date>='2026-08-01')&B.t.notna()&B.bookmaker.isin(SHARP)].copy()
 H=history()
 h=H[(H.game_date>='2026-08-01')&H.bookmaker.isin(SHARP)].copy()
 cols=['sport','gid','market','bookmaker','line','p1','p2','fair','t','u']
 Q=pd.concat([b[cols],h[cols]],ignore_index=True).drop_duplicates(['sport','gid','market','bookmaker','t'])
 Q=Q[Q.t.notna()].copy()
 # Build sharp reference at each snapshot.
 R=anchor(Q,'default',keys=['sport','gid','market','t'])
 # Consensus fallback for game environment when no sharp book exists.
 allb=B[(B.game_date>='2026-08-01')&B.t.notna()].copy()
 AC=consensus(allb,keys=['sport','gid','market','t'])
 timeline={}
 for name,D in [('sharp',R),('consensus',AC)]:
  mp={}
  for k,z in D.sort_values('t').groupby(K3,sort=False):
   mp[k]=(z.t.to_numpy(float),z.line.to_numpy(float),z.fair.to_numpy(float))
  timeline[name]=mp
 CACHE['timeline']=timeline
 return timeline

def lookup(mp,k,t):
 z=mp.get(k)
 if z is None or not np.isfinite(t):return (np.nan,np.nan,np.nan,np.nan,np.nan,np.nan)
 ts,ls,fs=z
 j=int(np.searchsorted(ts,t,side='right')-1)
 if j<0:return (np.nan,np.nan,np.nan,np.nan,np.nan,np.nan)
 return (ts[0],ls[0],fs[0],ts[j],ls[j],fs[j])

def attach_context(D,decision='t'):
 D=D.copy().reset_index(drop=True)
 if not len(D):return D
 M=game_mapping()
 if 'gid' in D:D=D.drop(columns='gid')
 D=D.merge(M,on=['sport','game_key'],how='left')
 TL=sb_timeline()
 n=len(D)
 fields=['open_spread','open_total','pre_spread','pre_total','close_spread','close_total',
         'steam','steam_close','steam_open_t','steam_pre_t','steam_close_t','pre_total_t','pre_spread_t','open_spread_line','pre_spread_line']
 F={c:np.full(n,np.nan) for c in fields}
 E=data('events.parquet')[['sport','gid','home','away','hs','away_score']].drop_duplicates(['sport','gid']).copy()
 E['gid']=E.gid.astype(str)
 em={(r.sport,r.gid):r for r in E.itertuples()}
 K=data('kalshi.parquet')[['ticker','side','market','line','first']].drop_duplicates(['ticker','side'])
 orient={(str(r.ticker),str(r.side)):(str(r.market),float(r.line),bool(r.first)) for r in K.itertuples()}

 for i,r in enumerate(D.itertuples(index=False)):
  if pd.isna(r.gid):continue
  sp=str(r.sport);gid=str(r.gid);t=float(getattr(r,decision)) if pd.notna(getattr(r,decision)) else np.nan
  tip=float(r.tipoff) if pd.notna(r.tipoff) else np.nan
  for mk,short in [('Spread','spread'),('Total','total')]:
   k=(sp,gid,mk)
   z=lookup(TL['sharp'],k,t)
   if not np.isfinite(z[3]):z=lookup(TL['consensus'],k,t)
   F['open_'+short][i]=abs(z[1]) if short=='spread' else z[1]
   F['pre_'+short][i]=abs(z[4]) if short=='spread' else z[4]
   F['pre_'+short+'_t'][i]=z[3]
   if short=='spread':
    F['open_spread_line'][i]=z[1];F['pre_spread_line'][i]=z[4]
   c=lookup(TL['sharp'],k,tip-1e-3 if np.isfinite(tip) else np.nan)
   if not np.isfinite(c[3]):c=lookup(TL['consensus'],k,tip-1e-3 if np.isfinite(tip) else np.nan)
   F['close_'+short][i]=abs(c[4]) if short=='spread' else c[4]
  o=orient.get((str(r.ticker),str(r.side)))
  if o is None and hasattr(r,'family') and str(r.family) in ['ML','Spread','Total']:
   o=parse_orientation(sp,gid,str(r.ticker),str(r.side),str(r.family),em)
  if o is not None:
   mk,line,first=o;k=(sp,gid,mk)
   z=lookup(TL['sharp'],k,t)
   if np.isfinite(z[3]) and z[3]>z[0]:
    a=shift1k(z[2],sp,mk,z[1],line);b=shift1k(z[5],sp,mk,z[4],line)
    F['steam'][i]=(b-a) if first else (a-b)
    F['steam_open_t'][i]=z[0];F['steam_pre_t'][i]=z[3]
   c=lookup(TL['sharp'],k,tip-1e-3 if np.isfinite(tip) else np.nan)
   if np.isfinite(c[3]) and c[3]>c[0]:
    a=shift1k(c[2],sp,mk,c[1],line);b=shift1k(c[5],sp,mk,c[4],line)
    F['steam_close'][i]=(b-a) if first else (a-b)
    F['steam_close_t'][i]=c[3]
 for c,v in F.items():D[c]=v
 ok=D.steam_pre_t.notna()
 assert (D.loc[ok,'steam_pre_t']<=D.loc[ok,decision]).all()
 return D

def parse_orientation(sp,gid,ticker,side,family,em):
 e=em.get((sp,gid))
 if e is None:return None
 bits=ticker.split('-')
 if len(bits)<3:return None
 suf=bits[-1]
 A=json_aliases()
 def codes(c):
  out=set()
  if sp in ['NBA','NHL','NFL','MLB']:
   out.add(str(c))
   for name,v in A['alias'].get(sp,{}).items():
    if v==c and len(name)<=4 and ' ' not in name:out.add(name.upper())
  elif sp in A['abbr']:
   v=A['abbr'][sp].get(c)
   if v:out.add(str(v).upper())
  return out
 line=np.nan;first=None
 try:
  if family=='Total':line=float(suf)-.5;first=True
  elif family=='ML':
   line=0.
   if suf in codes(e.home):first=True
   elif suf in codes(e.away):first=False
  elif family=='Spread':
   m=re.match(r'^([A-Z]+?)([0-9]+(?:[.][0-9]+)?)$',suf)
   if m:
    c=m.group(1);v=float(m.group(2))-.5
    if c in codes(e.home):line=-v;first=True
    elif c in codes(e.away):line=v;first=False
 except ValueError:return None
 if first is None:return None
 if side=='no':first=not first
 return family,float(line),bool(first)

@lru_cache(maxsize=None)
def json_aliases():
 return json.load(open(find('team_aliases.json')))

def shift1k(p,sp,mk,a,b):
 if not(np.isfinite(p) and np.isfinite(a) and np.isfinite(b)):return np.nan
 if mk=='ML' or abs(a-b)<1e-9:return float(p)
 adv=(a-b) if mk=='Total' else (b-a)
 return float(stats.norm.cdf(stats.norm.ppf(min(max(float(p),1e-5),1-1e-5))+adv/sigma(sp,mk)))

def kalshi_legs(which='latest'):
 key=('kalshi_legs',which)
 if key in CACHE:return CACHE[key]
 C=data('contracts.parquet').copy()
 K=data('canonical_tipoff_utc.parquet')[['sport','game_key','canonical_tip']]
 C=C.merge(K,on=['sport','game_key'],how='inner')
 C=C[C.hit.isin([0,1])&C.sport.isin(CORE)].copy()
 C['side']=C.side.astype(str).str.lower()
 cutoff=pd.Timestamp('2026-12-27',tz='America/Los_Angeles').timestamp()
 parts=[];audit=collections.Counter()
 ci=C.set_index('cid')
 tips=ci.canonical_tip
 f=pq.ParquetFile(find('quote_events.parquet'))
 for batch in f.iter_batches(batch_size=300000,columns=['cid','t','bid','ask','src']):
  q=batch.to_pandas();audit['quote_rows']+=len(q)
  q['tipoff']=q.cid.map(tips)
  q['ask']=q.ask.astype(float)/10000;q['bid']=q.bid.astype(float)/10000
  pre=q.tipoff.notna()&(q.t<q.tipoff)&(q.t<cutoff)
  audit['not_pregame_or_unmapped']+=int((~pre).sum())
  valid=pre&q.ask.between(.02,.98)&q.bid.between(0,.98)&(q.bid<=q.ask)&q.src.isin([0,2,3,4,5])
  q=q[valid].copy()
  if which=='early':
   q=q[q.t<=q.tipoff-3600]
  q=q.sort_values('t',kind='stable').drop_duplicates('cid',keep='first' if which=='early' else 'last')
  parts.append(q)
 Q=pd.concat(parts,ignore_index=True).sort_values('t',kind='stable').drop_duplicates('cid',keep='first' if which=='early' else 'last')
 del parts
 D=Q.drop(columns='tipoff').merge(C,on='cid',how='inner').rename(columns={'canonical_tip':'tipoff'})

 # Add supplemental real Kalshi quotes, including NFL and moneylines.
 X=data('crossbook.parquet',cols=None)
 X=X[['sport','game_key','game_date','ticker','side','family','ask','bid','hit','quote_ts','line' if 'line' in X else 'home_line']].copy()
 X['t']=ep(X.quote_ts)
 X=X.merge(K,on=['sport','game_key'],how='inner').rename(columns={'canonical_tip':'tipoff','family':'family'})
 X=X[(X.t<X.tipoff)&(X.t<cutoff)&X.ask.between(.02,.98)&X.bid.between(0,.98)&(X.bid<=X.ask)&X.hit.isin([0,1])].copy()
 if which=='early':X=X[X.t<=X.tipoff-3600]
 X['src']=9
 cols=['sport','game_key','game_date','ticker','side','family','ask','bid','hit','t','tipoff','src']
 A=data('player_features.parquet').copy()
 A['t']=ep(A.quote_ts)
 AA=A[['sport','game_key','game_date','ticker','side','family','ask','bid','hit','t']].merge(K,on=['sport','game_key'],how='inner').rename(columns={'canonical_tip':'tipoff'})
 AA=AA[(AA.t<AA.tipoff)&(AA.t<cutoff)&AA.ask.between(.02,.98)&AA.bid.between(0,.98)&(AA.bid<=AA.ask)&AA.hit.isin([0,1])].copy()
 if which=='early':AA=AA[AA.t<=AA.tipoff-3600]
 AA['src']=10
 D=pd.concat([D[cols],X[cols],AA[cols]],ignore_index=True)
 D['side']=D.side.astype(str).str.lower()
 D=D.sort_values('t',kind='stable').drop_duplicates(['ticker','side'],keep='first' if which=='early' else 'last')
 D=D[D.ask>=.80-1e-12].copy().reset_index(drop=True)
 D['leg_type']=np.where(D.family.isin(PROPS),np.where(D.side=='yes','player_yes','player_no'),
                 np.where(D.family.isin(['ML','Spread','TeamTotal']),'game_team','game_total'))
 D=attach_context(D)
 feat=['ticker','side','player_key','injury_status','history_date','min_mean10','min_trend','starter_rate10','usage_trend','dnp_rate10','team_pace','team_inj_out','is_b2b','quote_ts']
 A=A[feat].drop_duplicates(['ticker','side'])
 D=D.merge(A,on=['ticker','side'],how='left')
 ft=ep(D.quote_ts)
 # Player features are used only if their recorded quote and historical date precede the decision.
 valid=(ft<=D.t.to_numpy(float))&(D.history_date.notna().to_numpy())&(D.history_date.fillna('9999-12-31').astype(str).to_numpy(dtype=str)<D.game_date.astype(str).to_numpy(dtype=str))
 for c in ['injury_status','min_mean10','min_trend','starter_rate10','usage_trend','dnp_rate10','team_pace','team_inj_out','is_b2b']:
  D.loc[~valid,c]=np.nan
 D=leg_returns(D)
 assert (D.t<D.tipoff).all()
 assert (D.game_date<=MAX).all()
 audit['selected_highprob_legs']=len(D)
 audit['mapped_sportsbook_legs']=int(D.gid.notna().sum())
 audit['causal_steam_legs']=int(D.steam.notna().sum())
 CACHE[key]=D
 CACHE[('audit',which)]=dict(audit)
 return D

def leg_returns(D):
 D=D.copy().reset_index(drop=True)
 D['price']=pd.to_numeric(D.ask,errors='coerce')
 D['cost']=D.price+.07*D.price*(1-D.price)
 D['bust']=1-D.hit
 D['excess_bust']=D.bust-(1-D.price)
 D['payout']=np.where(D.hit==1,1/D.cost,0.)
 D['profit']=np.where(D.hit.isin([0,1])&D.cost.gt(0),D.payout-1,np.nan)
 D['result']=np.where(D.hit==1,1,-1)
 D['clv']=np.nan
 return D

LOWTOTAL={'NBA':220.,'NFL':42.,'NHL':5.5,'NCAAB':140.,'NCAAF':50.,'MLB':8.}

def legrecord(D,family,label,sport='CORE5',market='All',extra=None):
 e={}
 if D is not None and len(D):
  z=D[D.hit.isin([0,1])]
  if len(z):
   ex=meanstats(z,'excess_bust')
   e=dict(bust_rate=float(z.bust.mean()),mean_ask=float(z.ask.mean()),
      excess_bust_pp=float(100*z.excess_bust.mean()),excess_t_game=ex['t_game'],excess_t_date=ex['t_date'])
 if extra:e.update(extra)
 return record(D,'T3',family,label,sport,market,extra=e)

def veto_record(D,mask,family,label,sport='CORE5'):
 D=D.copy().reset_index(drop=True)
 mask=np.asarray(mask,bool)
 legrecord(D[mask],family,label+'|flagged',sport)
 legrecord(D[~mask],family,label+'|retained',sport)
 # Incremental profit per original leg from skipping flagged legs.
 D['veto_gain']=np.where(mask,-D.profit,0.)
 return record(D,'T3',family,label+'|veto_gain',sport,kind='diagnostic',col='veto_gain',
   extra=dict(flagged=int(mask.sum()),flagged_share=float(mask.mean()) if len(D) else None))

def blowout_track(D,sports,label):
 for timing,col in [('opening','open_spread'),('predecision','pre_spread'),('closing_diagnostic','close_spread')]:
  for th in [.80,.85,.90]:
   for typ in ['player_yes','player_no','game_team','game_total']:
    Z=D[(D.ask>=th-1e-12)&(D.leg_type==typ)&D[col].notna()]
    if not len(Z):continue
    fam=f'T3|{label}|blowout|{timing}|{typ}|ask>={th:.2f}'
    legrecord(Z[Z[col]<7.5],fam,'spread<7.5',label,typ)
    for spth in [7.5,10.,12.5,15.]:
     legrecord(Z[Z[col]>=spth],fam,f'spread>={spth:g}',label,typ)

def pace_track(D,label='CORE5'):
 for timing,col in [('opening','open_total'),('predecision','pre_total'),('closing_diagnostic','close_total')]:
  Z=D[D[col].notna()].copy()
  Z['low']=[v<=LOWTOTAL.get(sp,np.nan) for sp,v in zip(Z.sport,Z[col])]
  for th in [.80,.85,.90]:
   for typ in ['player_yes','player_no','game_team','game_total']:
    z=Z[(Z.ask>=th-1e-12)&(Z.leg_type==typ)]
    for low in [True,False]:
     legrecord(z[z.low==low],f'T3|{label}|pace|{timing}|{typ}|ask>={th:.2f}','low_total' if low else 'higher_total',label,typ)
  if timing=='predecision':
   for sp in NONSHADOW:
    z=Z[(Z.sport==sp)&(Z.leg_type=='player_yes')]
    for low in [True,False]:
     legrecord(z[z.low==low],f'T3|{sp}|pace|{timing}|player_yes|ask>=0.80','low_total' if low else 'higher_total',sp,'player_yes')
   z=Z[(Z.leg_type=='player_yes')&(Z.pre_total<Z.open_total)]
   legrecord(z,f'T3|{label}|pace|total_moved_down','player_yes',label,'player_yes')
 # Historical team pace, normalized only against earlier dates.
 P=D[D.team_pace.notna()&(D.leg_type=='player_yes')].copy()
 if len(P):
  flags=pd.Series(False,index=P.index);known=pd.Series(False,index=P.index)
  for sp,z in P.groupby('sport'):
   for day in sorted(z.game_date.unique()):
    prev=z[z.game_date<day].drop_duplicates('game_key')
    if len(prev)<20:continue
    med=prev.team_pace.median()
    ix=z.index[z.game_date==day]
    known.loc[ix]=True;flags.loc[ix]=P.loc[ix,'team_pace']<med
  for low in [True,False]:
   legrecord(P[known&(flags==low)],f'T3|{label}|pace|historical_team_pace','slow' if low else 'fast',label,'player_yes')

def steam_track(D,label='CORE5',col='steam',timing='causal'):
 Z=D[D[col].notna()].copy().reset_index(drop=True)
 for th in [.80,.85,.90]:
  z=Z[Z.ask>=th-1e-12].reset_index(drop=True)
  fam=f'T3|{label}|steam|{timing}|ask>={th:.2f}'
  legrecord(z,fam,'all_with_steam',label)
  legrecord(z[z[col]>-.02],fam,'no_adverse_steam_2pp',label)
  legrecord(z[z[col]>=.02],fam,'favorable_steam>=0.02',label)
  for st in [.02,.03,.05]:
   veto_record(z,z[col]<=-st+1e-12,fam,f'against>={st:.2f}',label)
 for typ in ['game_team','game_total']:
  z=Z[Z.leg_type==typ].reset_index(drop=True)
  for st in [.02,.03,.05]:
   veto_record(z,z[col]<=-st+1e-12,f'T3|{label}|steam|{timing}|{typ}',f'against>={st:.2f}',label)

def injury_track(D,label='CORE5'):
 P=D[D.leg_type.isin(['player_yes','player_no'])].copy()
 inj=P.injury_status.astype(str)
 for name,m in [
  ('injury_questionable_or_day_to_day',inj.isin(['Questionable','Day-To-Day','Doubtful','Out','Limited'])),
  ('injury_not_listed',inj.eq('Not listed')),
  ('minutes_trend_down_3plus',P.min_trend<=-3),
  ('minutes_trend_stable_or_up',P.min_trend>-3),
  ('bench_or_rotation',P.starter_rate10<.5),
  ('regular_starter',P.starter_rate10>=.5),
  ('recent_dnp',P.dnp_rate10>0),
  ('back_to_back',P.is_b2b==1)]:
  for typ in ['player_yes','player_no']:
   legrecord(P[m&(P.leg_type==typ)],f'T3|{label}|player_context|{typ}',name,label,typ)
 # Retrospective mechanism check: final margin is never used as a pre-placement feature.
 E=data('events.parquet')[['sport','gid','hs','away_score']].drop_duplicates(['sport','gid']).copy()
 E['gid']=E.gid.astype(str)
 Z=D.merge(E,on=['sport','gid'],how='left')
 margin=(Z.hs-Z.away_score).abs()
 blow=pd.Series(np.nan,index=Z.index)
 limits={'NBA':15,'NFL':17,'NHL':3,'NCAAF':21,'NCAAB':15,'MLB':5}
 lim=Z.sport.map(limits)
 blow[margin.notna()]=(margin[margin.notna()]>=lim[margin.notna()]).astype(float)
 for typ in ['player_yes','player_no','game_team','game_total']:
  for b in [0,1]:
   legrecord(Z[(Z.leg_type==typ)&(blow==b)],f'T3|{label}|retrospective_final_margin|{typ}',
      'actual_blowout' if b else 'actual_nonblowout',label,typ)

def prepared_tickets():
 if 'prepared_tickets' in CACHE:return CACHE['prepared_tickets']
 L,T=ticket_data()
 L=L.copy()
 L['tipoff']=L.canonical_tip
 # Use placement time only; missing placement cannot establish causality.
 L=attach_context(L,decision='t')
 L=leg_returns(L)
 # Player-prop steam proxy: Kalshi's own earlier-to-later pregame ask movement is not sharp steam.
 # Add sportsbook crossbook sequences for player props when two observations exist before placement.
 S=data('sportsbook_sequences.parquet').copy()
 S['sb_epoch']=ep(S.sb_ts)
 S=S[np.isfinite(S.sb_epoch)].sort_values('sb_epoch')
 sm={k:z for k,z in S.groupby(['ticker','side'],sort=False)}
 L['prop_sb_move']=np.nan
 for i,r in L.iterrows():
  if not bool(r.is_prop) or pd.isna(r.t):continue
  z=sm.get((r.ticker,r.side))
  if z is None:continue
  z=z[(z.sb_epoch<=r.t)]
  if pd.notna(r.tipoff):z=z[z.sb_epoch<r.tipoff]
  if len(z)>=2 and z.sb_epoch.iloc[-1]>z.sb_epoch.iloc[0]:
   L.at[i,'prop_sb_move']=float(z.sb_fair.iloc[-1]-z.sb_fair.iloc[0])
 CACHE['prepared_tickets']=(L,T)
 return L,T

def ticket_frame(T,L):
 T=T.copy().reset_index(drop=True)
 # Cluster tickets that share any game into connected components.
 parent={}
 def root(x):
  parent.setdefault(x,x)
  while parent[x]!=x:
   parent[x]=parent[parent[x]];x=parent[x]
  return x
 def union(a,b):
  a=root(a);b=root(b)
  if a!=b:parent[b]=a
 games=L.groupby('combo').game_key.apply(lambda x:sorted(set(x))).to_dict()
 for c in T.combo:
  gs=games.get(c,[])
  root('ticket:'+str(c))
  for g in gs:union('ticket:'+str(c),'game:'+str(g))
 T['game_key']=[root('ticket:'+str(c)) for c in T.combo]
 T['games_list']=[games.get(c,[]) for c in T.combo]
 T['stake']=pd.to_numeric(T.stake,errors='coerce')
 T['pnl']=pd.to_numeric(T.pnl,errors='coerce')
 T=T[T.stake.gt(0)&T.pnl.notna()].copy()
 T['profit']=T.pnl/T.stake
 T['payout']=(T.pnl+T.stake)/T.stake
 T['result']=np.where(T.pnl>0,1,-1)
 T['sport']=np.where(T.sports.astype(str).str.contains('NCAAB'),'NCAAB','CORE5')
 T['clv']=np.nan
 return T.reset_index(drop=True)

def money(T):
 if T is None or not len(T):return dict(tickets=0,stake=0.,pnl=0.,roi=None)
 st=float(T.stake.sum());pn=float(T.pnl.sum())
 return dict(tickets=int(len(T)),stake=st,pnl=pn,roi=pn/st if st else None,
   wins=int((T.pnl>0).sum()),losses=int((T.pnl<0).sum()))

def correlation_track():
 L,T=prepared_tickets()
 out={}
 Z=L[L.pregame&L.hit.isin([0,1])&L.ask.between(.01,.999)].copy()
 Z=Z.drop_duplicates(['combo','ticker','side'])
 pairs=[]
 for c,g in Z.groupby('combo',sort=False):
  rows=list(g.itertuples(index=False))
  for a,b in itertools.combinations(rows,2):
   same=a.game_key==b.game_key
   if same and a.player and a.player==b.player and bool(a.is_prop) and bool(b.is_prop):typ='same_player_multi_stat'
   elif same:typ='same_game_other'
   else:typ='different_games_same_slate' if a.game_date==b.game_date else 'different_dates'
   spread=a.pre_spread if same else np.nan
   pairs.append((c,a.game_key if same else 'ticket:'+str(c),max(a.game_date,b.game_date),typ,
      float(a.bust*b.bust),(1-a.ask)*(1-b.ask),
      bool(a.ask>=.8 and b.ask>=.8),spread,
      bool(a.leg_type=='player_yes' and b.leg_type=='player_yes'),
      a.sport if a.sport==b.sport else 'MIXED'))
 P=pd.DataFrame(pairs,columns=['combo','game_key','game_date','pair_type','co_bust','expected','both_high','spread','both_player_yes','sport'])
 if len(P):
  P['excess']=P.co_bust-P.expected
  groups=[(typ,P[P.pair_type==typ]) for typ in sorted(P.pair_type.unique())]
  same=P.pair_type.isin(['same_player_multi_stat','same_game_other'])
  for th in [7.5,10.,12.5,15.]:
   groups.append((f'same_game_spread>={th:g}',P[same&(P.spread>=th)]))
   groups.append((f'same_game_player_yes_spread>={th:g}',P[same&P.both_player_yes&(P.spread>=th)]))
  groups.append(('same_game_spread<7.5',P[same&(P.spread<7.5)]))
  for name,g in groups:
   for scope,z in [('all',g),('both_ask>=0.80',g[g.both_high])]:
    z=z.copy().reset_index(drop=True)
    if not len(z):continue
    # Equal-weight tickets so tickets with many legs do not dominate inference.
    agg=z.groupby('combo',as_index=False).agg(game_key=('game_key','first'),game_date=('game_date','max'),
       co_bust=('co_bust','mean'),expected=('expected','mean'),excess=('excess','mean'),pairs=('excess','size'))
    info=dict(pairs=int(len(z)),tickets=int(len(agg)),observed_co_bust=float(z.co_bust.mean()),
      expected_independent=float(z.expected.mean()),
      excess_pp=float(100*(z.co_bust.mean()-z.expected.mean())),
      ratio=float(z.co_bust.sum()/z.expected.sum()) if z.expected.sum()>0 else None,
      ticket_weighted_observed=float(agg.co_bust.mean()),ticket_weighted_expected=float(agg.expected.mean()))
    record(agg,'T3','T3|tickets|correlation',f'{name}|{scope}','CORE5','Pairs',kind='diagnostic',col='excess',extra=info)
    out[f'{name}|{scope}']=info

 # Same-slate macro correlation across unique legs, including different tickets.
 U=Z.drop_duplicates(['ticker','side']).copy()
 daily=[]
 for day,g in U.groupby('game_date'):
  if len(g)<2:continue
  b=g.bust.to_numpy(float);p=(1-g.ask).to_numpy(float);n=len(g)
  obs=(b.sum()**2-(b**2).sum())/(n*(n-1))
  ex=(p.sum()**2-(p**2).sum())/(n*(n-1))
  daily.append(dict(game_date=day,game_key='slate:'+day,sport='CORE5',legs=n,bust_rate=float(b.mean()),
    expected_bust=float(p.mean()),co_bust=float(obs),expected=float(ex),excess=float(obs-ex)))
 DD=pd.DataFrame(daily)
 if len(DD):
  record(DD,'T3','T3|tickets|correlation','same_slate_unique_legs','CORE5','Pairs',kind='diagnostic',col='excess',
    extra=dict(observed_co_bust=float(DD.co_bust.mean()),expected_independent=float(DD.expected.mean()),
               excess_pp=float(100*DD.excess.mean())))
  out['same_slate_unique_legs']=dict(dates=len(DD),observed_co_bust=float(DD.co_bust.mean()),
    expected_independent=float(DD.expected.mean()),excess_pp=float(100*DD.excess.mean()),
    daily_excess_sd_pp=float(100*(DD.bust_rate-DD.expected_bust).std()))
 return dict(correlations=out,slates=DD.to_dict('records'))

def risk_flags(D):
 D=D.reset_index(drop=True)
 low=np.array([bool(np.isfinite(v) and v<=LOWTOTAL.get(sp,np.nan)) for sp,v in zip(D.sport,D.pre_total)],bool)
 py=D.leg_type.eq('player_yes').to_numpy()
 f={
  'player_yes_spread_7.5':py&(D.pre_spread.to_numpy(float)>=7.5),
  'player_yes_spread_10':py&(D.pre_spread.to_numpy(float)>=10),
  'player_yes_spread_15':py&(D.pre_spread.to_numpy(float)>=15),
  'player_yes_low_total':py&low,
  'steam_against_0.02':D.steam.to_numpy(float)<=-.02,
  'steam_against_0.03':D.steam.to_numpy(float)<=-.03,
  'steam_against_0.05':D.steam.to_numpy(float)<=-.05,
  'ask_0.80_to_0.85':(D.ask.to_numpy(float)>=.80)&(D.ask.to_numpy(float)<.85),
 }
 if 'prop_sb_move' in D:f['player_sportsbook_move_against_0.03']=D.prop_sb_move.to_numpy(float)<=-.03
 return f

def walkforward_track():
 D=kalshi_legs('latest')
 D=D[D.sport.isin(NONSHADOW)].copy().reset_index(drop=True)
 L,T=prepared_tickets()
 TT=ticket_frame(T,L)
 # Exclude tickets containing live legs from the pregame ticket evaluation.
 livecombos=set(L.loc[~L.pregame,'combo'])
 TT['all_pregame']=~TT.combo.isin(livecombos)
 # Ticket decision date: Pacific placement date, otherwise first game date.
 TT['decision_date']=[pd.Timestamp(t,unit='s',tz='UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')
    if pd.notna(t) else d for t,d in zip(TT.placed_t,TT.game_date)]
 # Use the earliest date to ensure training precedes placement and every game on the ticket.
 TT['eval_date']=[min(a,str(b)) for a,b in zip(TT.decision_date,TT.date_min)]

 # Map Kalshi keys to sportsbook gids to enforce overlap checks under both identifiers.
 M=game_mapping()
 mp={(r.sport,r.game_key):str(r.gid) for r in M.itertuples()}
 def ids(sp,g):
  out={str(g)}
  if (sp,g) in mp:out.add(str(sp)+':gid:'+mp[(sp,g)])
  
  return out

 ticket_groups={c:g.copy().reset_index(drop=True) for c,g in L.groupby('combo')}
 folds=[];rows=[];legout=[]
 eligible=TT[TT.all_pregame&TT.sport.ne('NCAAB')].copy()
 for day in sorted(eligible.eval_date.unique()):
  test=eligible[eligible.eval_date==day]
  testids=set()
  for c in test.combo:
   for r in ticket_groups[c].itertuples():testids|=ids(r.sport,r.game_key)
  train=D[D.game_date<day].copy()
  if len(train):
   overlap=np.array([bool(ids(sp,g)&testids) for sp,g in zip(train.sport,train.game_key)])
   removed=int(overlap.sum());train=train.loc[~overlap].reset_index(drop=True)
  else:removed=0
  if len(train)<200 or train.game_date.nunique()<5:continue
  trainids=set()
  for sp,g in train[['sport','game_key']].drop_duplicates().itertuples(index=False):trainids|=ids(sp,g)
  assert not(trainids&testids)
  assert train.game_date.max()<day
  flags=risk_flags(train)
  chosen=[];scores={}
  for name,m in flags.items():
   z=train.loc[m]
   if len(z)>=50 and z.game_key.nunique()>=10:
    excess=float(z.excess_bust.mean());roi=float(z.profit.mean())
    scores[name]=dict(n=int(len(z)),excess_bust=excess,roi=roi)
    if excess>.01 and roi<0:chosen.append(name)
  # Limit to the three strongest training signals to avoid vetoing nearly every long ticket.
  chosen=sorted(chosen,key=lambda n:scores[n]['excess_bust'],reverse=True)[:3]
  folds.append(dict(date=day,train_max=str(train.game_date.max()),train_legs=len(train),
     train_games=int(train.game_key.nunique()),removed_overlap=removed,game_overlap=0,chosen=chosen,scores=scores))
  for r in test.itertuples():
   g=ticket_groups[r.combo]
   ff=risk_flags(g)
   high=g.ask.to_numpy(float)>=.8
   veto=np.zeros(len(g),bool)
   for n in chosen:
    if n in ff:veto|=ff[n]&high
   rec=r._asdict();rec.pop('Index',None)
   rec['veto']=bool(veto.any());rec['vetoed_legs']=int(veto.sum())
   rec['steam_veto']=bool(((g.steam<=-.02).to_numpy()&high).any())
   rec['blowout_veto']=bool((ff['player_yes_spread_10']&high).any())
   rows.append(rec)
   gg=g.copy();gg['veto']=veto;legout.append(gg)

 W=pd.DataFrame(rows)
 if not len(W):return dict(folds=folds,error='No walk-forward tickets')
 W['game_date']=W.eval_date
 base=money(W);kept=money(W[~W.veto]);removed=money(W[W.veto])
 record(W,'T3','T3|tickets|walkforward','baseline','CORE5','Tickets',extra=dict(dollar_metrics=base))
 record(W[~W.veto],'T3','T3|tickets|walkforward','retained','CORE5','Tickets',extra=dict(dollar_metrics=kept))
 record(W[W.veto],'T3','T3|tickets|walkforward','vetoed','CORE5','Tickets',extra=dict(dollar_metrics=removed))
 W['veto_gain']=np.where(W.veto,-W.profit,0.)
 record(W,'T3','T3|tickets|walkforward','veto_gain','CORE5','Tickets',kind='diagnostic',col='veto_gain',
   extra=dict(dollar_gain=float(-removed['pnl'])))
 for name in ['steam_veto','blowout_veto']:
  record(W[~W[name]],'T3','T3|tickets|fixed_filter',name+'|retained','CORE5','Tickets',extra=dict(dollar_metrics=money(W[~W[name]])))
  record(W[W[name]],'T3','T3|tickets|fixed_filter',name+'|vetoed','CORE5','Tickets',extra=dict(dollar_metrics=money(W[W[name]])))
 LG=pd.concat(legout,ignore_index=True)
 LG=LG[LG.hit.isin([0,1])&(LG.ask>=.8)].drop_duplicates(['ticker','side']).reset_index(drop=True)
 veto_record(LG,LG.veto.to_numpy(bool),'T3|tickets|walkforward_legs','learned')
 dec=W[W.game_date=='2026-12-26']
 W.drop(columns=['games_list']).to_parquet(OUT/'walkforward_tickets.parquet',index=False,compression='zstd')
 return dict(baseline=base,retained=kept,vetoed=removed,dollar_gain=float(-removed['pnl']),
   dec26=dict(baseline=money(dec),retained=money(dec[~dec.veto]),vetoed=money(dec[dec.veto])),
   folds=folds,fold_game_overlap=0,
   note='Veto skips the entire original ticket; no replacement ticket price is assumed. Training uses earlier-date real Kalshi board legs.')

def ticket_summary_track():
 L,T=prepared_tickets()
 TT=ticket_frame(T,L)
 out=dict(all=money(TT),source=json.load(open(find('ticket_source.json'))))
 live=set(L.loc[~L.pregame,'combo'])
 out['all_pregame']=money(TT[~TT.combo.isin(live)])
 out['contains_live_or_unknown_timing']=money(TT[TT.combo.isin(live)])
 Z=L[L.pregame&L.hit.isin([0,1])&L.ask.between(.8,.999)].drop_duplicates(['ticker','side']).reset_index(drop=True)
 for scope,z in [('nonshadow',Z[Z.sport!='NCAAB']),('NCAAB',Z[Z.sport=='NCAAB'])]:
  label='CORE5' if scope=='nonshadow' else 'NCAAB'
  for typ in ['player_yes','player_no','game_team','game_total']:
   legrecord(z[z.leg_type==typ],f'T3|real_ticket_legs|{label}',typ,label,typ)
  zz=z[z.steam.notna()].reset_index(drop=True)
  for st in [.02,.03,.05]:
   veto_record(zz,zz.steam<=-st+1e-12,f'T3|real_ticket_legs|{label}|steam',f'against>={st:.2f}',label)
  zz=z[z.prop_sb_move.notna()].reset_index(drop=True)
  for st in [.02,.03,.05]:
   veto_record(zz,zz.prop_sb_move<=-st+1e-12,f'T3|real_ticket_legs|{label}|player_sportsbook_move',f'against>={st:.2f}',label)

 D=L[(L.game_date=='2026-12-26')].copy()
 dec_combos=set(D.combo)
 DT=TT[TT.combo.isin(dec_combos)]
 out['dec26']=money(DT)
 U=D[D.hit.isin([0,1])].drop_duplicates(['ticker','side']).copy()
 out['dec26_coverage']=dict(leg_occurrences=len(D),unique_settled_legs=len(U),
   pregame_occurrences=int(D.pregame.sum()),unique_busted=int((U.hit==0).sum()),
   unique_highprob=int((U.ask>=.8).sum()),unique_highprob_busted=int(((U.ask>=.8)&(U.hit==0)).sum()),
   sportsbook_mapped=int(U.gid.notna().sum()),steam_available=int(U.steam.notna().sum()))
 groups=[]
 for (typ,pre),g in U.groupby(['leg_type','pregame']):
  h=g[g.ask>=.8]
  groups.append(dict(leg_type=typ,pregame=bool(pre),legs=len(g),busts=int(g.bust.sum()),
    highprob_legs=len(h),highprob_busts=int(h.bust.sum()),
    highprob_bust_rate=float(h.bust.mean()) if len(h) else None,
    highprob_expected_bust=float((1-h.ask).mean()) if len(h) else None))
 out['dec26_by_type']=groups
 H=U[(U.ask>=.8)&U.pregame].copy()
 for typ in ['player_yes','player_no','game_team','game_total']:
  z=H[H.leg_type==typ]
  for name,m in [('spread>=10',z.pre_spread>=10),('spread<10',z.pre_spread<10),
                 ('steam_against>=0.02',z.steam<=-.02)]:
   legrecord(z[m],f'T3|dec26|{typ}',name,'CORE5',typ)
 alldec=[]
 for typ in ['player_yes','player_no','game_team','game_total']:
  z=U[(U.leg_type==typ)&(U.ask>=.8)]
  for name,m in [('all',pd.Series(True,index=z.index)),('close_spread>=10',z.close_spread>=10),
                 ('close_spread<10',z.close_spread<10),('opening_spread>=10',z.open_spread>=10),
                 ('closing_steam_against>=0.02',z.steam_close<=-.02),
                 ('closing_steam_available',z.steam_close.notna())]:
   q=z[m]
   alldec.append(dict(leg_type=typ,group=name,legs=int(len(q)),busts=int(q.bust.sum()),
      bust_rate=float(q.bust.mean()) if len(q) else None,
      expected_bust=float((1-q.ask).mean()) if len(q) else None))
 out['dec26_all_timing_diagnostic']=alldec
 out['dec26_coverage']['closing_steam_available']=int(U.steam_close.notna().sum())
 out['dec26_coverage']['tipoff_sources']={str(k):int(v) for k,v in U.tipoff_source.value_counts().items()}
 bust=H[H.hit==0].copy()
 counts=D.groupby(['ticker','side']).size().rename('ticket_occurrences').reset_index()
 bust=bust.merge(counts,on=['ticker','side'],how='left').sort_values('ticket_occurrences',ascending=False)
 cols=['sport','ticker','side','leg_type','ask','ticket_occurrences','open_spread','pre_spread','close_spread','pre_total','steam','injury']
 out['dec26_highprob_busts']=bust[cols].head(40).to_dict('records')
 out['dec26_tickets']=DT[['combo','tag','n_legs','n_miss','stake','pnl','sports']].to_dict('records')
 # Attribute losing tickets by whether they contained a high-probability bust.
 hb=set(D.loc[(D.ask>=.8)&(D.hit==0),'combo'])
 out['dec26_with_highprob_bust']=money(DT[DT.combo.isin(hb)])
 out['dec26_without_highprob_bust']=money(DT[~DT.combo.isin(hb)])
 return out

def track3(s):
 if s in [20,21,22,23,24]:
  sp=['NBA','NFL','NHL','NCAAF','NCAAB'][s-20]
  D=kalshi_legs('latest');D=D[D.sport==sp].reset_index(drop=True)
  blowout_track(D,[sp],sp)
  return dict(audit=CACHE.get(('audit','latest')),sport=sp,legs=len(D))
 if s==25:
  D=kalshi_legs('latest');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  blowout_track(D,NONSHADOW,'CORE5')
  return dict(audit=CACHE.get(('audit','latest')),legs=len(D))
 if s==26:
  D=kalshi_legs('latest');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  pace_track(D);return dict(audit=CACHE.get(('audit','latest')))
 if s==27:
  D=kalshi_legs('latest');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  steam_track(D);return dict(audit=CACHE.get(('audit','latest')))
 if s==28:
  D=kalshi_legs('latest');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  steam_track(D,col='steam_close',timing='closing_diagnostic')
  return dict(note='Closing diagnostic may use sportsbook information after the Kalshi quote; not a pre-placement signal.')
 if s==29:
  D=kalshi_legs('latest');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  injury_track(D);return {}
 if s==30:return correlation_track()
 if s==31:return walkforward_track()
 if s==32:return ticket_summary_track()
 if s==33:
  D=kalshi_legs('early');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  steam_track(D,timing='early_causal')
  for typ in ['player_yes','player_no','game_team','game_total']:
   z=D[D.leg_type==typ]
   legrecord(z,'T3|CORE5|early',typ,'CORE5',typ)
   for th in [7.5,10.,12.5,15.]:
    legrecord(z[z.pre_spread>=th],f'T3|CORE5|early|{typ}',f'spread>={th:g}','CORE5',typ)
  return dict(audit=CACHE.get(('audit','early')))
 if s==34:
  D=kalshi_legs('latest');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  # One leg per game and type, selected by earliest? Use deterministic contract order independent of outcome.
  U=D.sort_values(['game_key','ticker','side']).drop_duplicates(['game_key','leg_type']).reset_index(drop=True)
  for typ in ['player_yes','player_no','game_team','game_total']:
   z=U[U.leg_type==typ].reset_index(drop=True)
   legrecord(z,'T3|CORE5|one_per_game',typ,'CORE5',typ)
   for th in [7.5,10.,12.5,15.]:
    veto_record(z,z.pre_spread>=th,f'T3|CORE5|one_per_game|{typ}',f'spread>={th:g}')
  for src,z in D.groupby('src'):
   legrecord(z,'T3|CORE5|source',str(src))
  liquid=D[(D.ask-D.bid)<=.03]
  for typ in ['player_yes','player_no','game_team','game_total']:
   legrecord(liquid[liquid.leg_type==typ],'T3|CORE5|liquid',typ,'CORE5',typ)
  return {}
 if s==35:
  D=kalshi_legs('latest')
  N=D[D.sport=='NCAAB'].reset_index(drop=True)
  pace_track(N,'NCAAB');steam_track(N,'NCAAB')
  # Real-ticket steam vetoes, including tickets with some live legs reported separately.
  L,T=prepared_tickets();TT=ticket_frame(T,L)
  out={}
  for name in ['steam_0.02','steam_0.03','steam_0.05','player_blowout_10']:
   flagged=set()
   for c,g in L.groupby('combo'):
    h=g[g.pregame&(g.ask>=.8)]
    if name.startswith('steam'):
     m=h.steam<=-float(name.split('_')[1])
    else:m=(h.leg_type=='player_yes')&(h.pre_spread>=10)
    if m.any():flagged.add(c)
   live=set(L.loc[~L.pregame,'combo'])
   z=TT[~TT.combo.isin(live)&TT.sport.ne('NCAAB')]
   a=z[~z.combo.isin(flagged)];b=z[z.combo.isin(flagged)]
   out[name]=dict(baseline=money(z),retained=money(a),vetoed=money(b))
   record(a,'T3','T3|tickets|all_history_fixed',name+'|retained','CORE5','Tickets',extra=dict(dollar_metrics=money(a)))
   record(b,'T3','T3|tickets|all_history_fixed',name+'|vetoed','CORE5','Tickets',extra=dict(dollar_metrics=money(b)))
  return out
 raise ValueError(s)

def main():
 global SHARD
 ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=int(os.environ.get('AGENT37_SHARD_INDEX','0')))
 SHARD=ap.parse_args().shard
 start=time.time()
 prepath=find('preregistration.json')
 pre=json.load(open(prepath));assert len(pre['primary_hypotheses'])<=12
 if SHARD<14:details=track1(SHARD)
 elif SHARD<20:details=track2(SHARD)
 elif SHARD<36:details=track3(SHARD)
 else:raise ValueError(SHARD)
 names=[r['hypothesis'] for r in LEDGER]
 assert len(names)==len(set(names)),[n for n,c in collections.Counter(names).items() if c>1][:10]
 dump(OUT/'ledger.json',LEDGER)
 dump(OUT/'details.json',details)
 dump(OUT/'verification.json',dict(shard=SHARD,version='AFL-15',seconds=time.time()-start,
   preregistration_sha256=hashlib.sha256(prepath.read_bytes()).hexdigest(),
   checks=CHECKS,max_game_date=max([v['max'] for v in CHECKS.values() if v.get('max')] or [None]) if CHECKS else None,
   rows_ge_2026_12_27=sum(v['rows_ge_2026_12_27'] for v in CHECKS.values()),tests=len(LEDGER)))
 print('AFL-15 shard',SHARD,'tests',len(LEDGER),'seconds',round(time.time()-start,1),flush=True)

if __name__=='__main__':main()
