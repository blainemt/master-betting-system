#!/usr/bin/env python3
"""AFL-17 sports staging. Research/paper only. No data after 2026-12-26."""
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

def shift1k(p,sp,mk,a,b):
 if not(np.isfinite(p) and np.isfinite(a) and np.isfinite(b)):return np.nan
 if mk=='ML' or abs(a-b)<1e-9:return float(p)
 adv=(a-b) if mk=='Total' else (b-a)
 return float(stats.norm.cdf(stats.norm.ppf(min(max(float(p),1e-5),1-1e-5))+adv/sigma(sp,mk)))

def save16(d,n):
 d=d.copy()
 for c in ['game_date','slate_date_ticket','date_min','date_max']:
  if c in d:
   v=d[c].dropna().astype(str).str[:10]
   assert int((v>='2026-12-27').sum())==0,(n,c)
 for c in d:
  if d[c].dtype==object:
   nn=d[c].dropna()
   if len(nn) and isinstance(nn.iloc[0],(list,dict,set)):
    d[c]=d[c].map(lambda x:json.dumps(clean(x)) if isinstance(x,(list,dict)) else (json.dumps(sorted(x)) if isinstance(x,set) else x))
 d.to_parquet(OUT/n,index=False,compression='zstd')
 print('saved',n,len(d),(OUT/n).stat().st_size,flush=True)

K3=['sport','gid','market']
def fast_anchor(F):
 keys=K3+['t']
 S=F[F.bookmaker.isin(SHARP)].copy()
 if not len(S):return pd.DataFrame(columns=keys+['ref_line','ref_fair','ref_u','ref_book'])
 pin=S[S.bookmaker=='pinnacle'][keys].drop_duplicates()
 pin['_pin']=1
 S=S.merge(pin,on=keys,how='left')
 S=S[S._pin.isna()|(S.bookmaker=='pinnacle')].drop(columns='_pin')
 cnt=S.groupby(keys+['line'],sort=False,observed=True).size().rename('cnt').reset_index()
 med=S.groupby(keys,sort=False,observed=True).line.median().rename('med').reset_index()
 cnt=cnt.merge(med,on=keys,how='left')
 cnt['dist']=(cnt.line-cnt['med']).abs()
 cnt=cnt.sort_values(keys+['cnt','dist','line'],ascending=[True]*len(keys)+[False,True,True],kind='stable')
 chosen=cnt.drop_duplicates(keys)[keys+['line']]
 Z=S.merge(chosen,on=keys+['line'],how='inner')
 a=Z.groupby(keys,sort=False,observed=True).agg(ref_line=('line','first'),ref_fair=('fair','median'),
    ref_u=('u','min'),ref_book=('bookmaker','first')).reset_index()
 return a

def lag_labels(x):
 x=np.abs(np.asarray(x,float))
 return np.select([x<1e-8,np.isclose(x,.5),x>=1-1e-8],['same_line','half_point','full_point_or_more'],default='other_fraction')

def stage_sports():
 H,B,audit=load_all_sports()
 E=data('events.parquet')[['sport','gid','hs','away_score']].copy()
 E['sport']=E.sport.astype(str);E['gid']=E.gid.astype(str)
 E=E.drop_duplicates(['sport','gid'])
 # Export sharp timeline for Kalshi staging.
 recent=H[(H.game_date.astype(str)>='2026-08-01')&H.bookmaker.isin(SHARP)].copy()
 for c in ['sport','gid','game_date','market','bookmaker']:recent[c]=recent[c].astype(str)
 # Sharp timeline is constructed independently by the Kalshi staging job.
 del recent;gc.collect()

 out=[];aud2=collections.Counter()
 for sp in CORE:
  for mk in ['Total','Spread']:
   Q=H[(H.sport==sp)&(H.market==mk)].copy()
   if not len(Q):continue
   for c in ['sport','gid','game_date','market','bookmaker','source_kind']:Q[c]=Q[c].astype(str)
   Q=Q.reset_index(drop=True)
   F=Q[np.isfinite(Q.u)&(Q.u<=Q.t)&((Q.t-Q.u)<=600)].copy()
   aud2['quotes']+=len(Q);aud2['fresh_quotes']+=len(F)
   A=fast_anchor(F)
   S=F[F.bookmaker.isin(SOFT_EXT)].merge(A,on=K3+['t'],how='inner')
   S=S[(np.abs(S.u-S.ref_u)<=600)].copy()
   if not len(S):continue
   # Leave-one-out peer median among standard soft books.
   peers=F[F.bookmaker.isin(SOFT)][K3+['t','bookmaker','line','fair']].merge(A[K3+['t','ref_line']],on=K3+['t'],how='inner')
   peers['pf']=shift(peers.fair.to_numpy(float),sp,mk,peers.line.to_numpy(float),peers.ref_line.to_numpy(float))
   piv=peers.pivot_table(index=K3+['t'],columns='bookmaker',values='pf',aggfunc='first')
   # Compute peer median only for rows that could qualify, later.
   rp=shift(S.ref_fair.to_numpy(float),sp,mk,S.ref_line.to_numpy(float),S.line.to_numpy(float))
   sides=[]
   for first in [True,False]:
    z=S.copy();z['first']=first
    z['price']=z.p1 if first else z.p2
    z['sharp_p']=rp if first else 1-rp
    z['edge']=z.sharp_p-z.price
    lag=(z.ref_line-z.line) if mk=='Total' else (z.line-z.ref_line)
    z['line_lag']=lag if first else -lag
    sides.append(z[z.edge>=.02-1e-12])
   Z=pd.concat(sides,ignore_index=True)
   del sides
   if not len(Z):continue
   Z=Z.merge(E,on=['sport','gid'],how='inner')
   Z=Z[Z.hs.notna()&Z.away_score.notna()].copy()
   # Peer anomaly calculation.
   if len(piv):
    idx=pd.MultiIndex.from_frame(Z[K3+['t']])
    vals=piv.reindex(idx).to_numpy(float,copy=True)
    bc={b:i for i,b in enumerate(piv.columns)}
    for i,b in enumerate(Z.bookmaker):
     j=bc.get(b)
     if j is not None:vals[i,j]=np.nan
    Z['peer_n']=np.isfinite(vals).sum(axis=1)
    Z['peer_fair']=np.nan
    has=Z.peer_n.to_numpy()>0
    if has.any():Z.loc[has,'peer_fair']=np.nanmedian(vals[has],axis=1)
   else:
    Z['peer_n']=0;Z['peer_fair']=np.nan

   sh=F[F.bookmaker.isin(SHARP)][K3+['t','bookmaker','line','fair']].merge(A[K3+['t','ref_line','ref_book']],on=K3+['t'],how='inner')
   sh=sh[(sh.bookmaker!=sh.ref_book)&(sh.ref_book=='pinnacle')].copy()
   sh['sf']=shift(sh.fair.to_numpy(float),sp,mk,sh.line.to_numpy(float),sh.ref_line.to_numpy(float))
   other=sh.groupby(K3+['t'],as_index=False).sf.median()
   Z=Z.merge(other,on=K3+['t'],how='left')
   soft_ref=shift(Z.fair.to_numpy(float),sp,mk,Z.line.to_numpy(float),Z.ref_line.to_numpy(float))
   over=Z.p1+Z.p2-1
   Z['anomaly']=((Z.edge>.15)|(over<-.01)|(over>.15)|
      ((Z.line-Z.ref_line).abs()/sigma(sp,mk)>.35)|
      ((Z.peer_n>=2)&((soft_ref-Z.peer_fair).abs()>.08))|
      (np.isfinite(Z.sf)&((Z.sf-Z.ref_fair).abs()>.08))).astype(bool)
   Z['book']=Z.bookmaker
   Z['lag_type']=lag_labels(Z.line_lag)
   Z=Z.sort_values(['t','edge','book','first'],ascending=[True,False,True,False],kind='stable').reset_index(drop=True)

   # Filter to full-point line lag before selecting the first bet.
   selected=[]
   def select(frame,tag):
    if not len(frame):return
    z=frame.drop_duplicates(K3).copy()
    z['selection']=tag
    selected.append(z)
   op=B[(B.sport==sp)&(B.market==mk)&B.phase.isin(['open','open_earliest','open_multi'])&B.t.notna()].copy()
   op_pairs=set(zip(op.gid.astype(str),op.t.astype(float)))
   is_open=np.array([(str(g),float(t)) in op_pairs for g,t in zip(Z.gid,Z.t)],bool)
   Z['is_opening']=is_open
   earliest=op.groupby('gid').t.min().to_dict()
   is_earliest=np.array([str(g) in earliest and float(t)==float(earliest[str(g)]) for g,t in zip(Z.gid,Z.t)],bool)
   for window,wm in [('opening',is_open),('all_pregame',np.ones(len(Z),bool)),('earliest_opening',is_earliest)]:
    for bookgroup in ['overall','draftkings','non_draftkings']:
     bm=Z.book.isin(SOFT).to_numpy(dtype=bool,copy=True)
     if bookgroup=='draftkings':bm&=(Z.book=='draftkings').to_numpy()
     if bookgroup=='non_draftkings':bm&=(Z.book!='draftkings').to_numpy()
     base=wm&bm&(Z.edge.to_numpy()>=.03-1e-12)
     favorable=Z.line_lag.to_numpy()>=1-1e-8
     select(Z[base&favorable&~Z.anomaly.to_numpy(bool)],f'{window}|{bookgroup}|clean')
     if window!='earliest_opening':
      select(Z[base&favorable],f'{window}|{bookgroup}|including_anomalies')
      select(Z[base&(np.abs(Z.line_lag.to_numpy())>=1-1e-8)&~Z.anomaly.to_numpy(bool)],f'{window}|{bookgroup}|absolute')
   for book_one in SOFT_EXT:
    bm=(Z.book==book_one).to_numpy(bool,copy=True)
    if book_one=='caesars':bm|=(Z.book=='williamhill_us').to_numpy(bool)
    if book_one=='williamhill_us':bm|=(Z.book=='caesars').to_numpy(bool)
    select(Z[bm&(Z.edge.to_numpy()>=.03-1e-12)&(Z.line_lag.to_numpy()>=1-1e-8)&~Z.anomaly.to_numpy(bool)],f'all_pregame|book_{book_one}|clean')
   if not selected:continue
   P=pd.concat(selected,ignore_index=True)

   # Closing consensus from recorded closing phase; fallback to latest pregame snapshot.
   cl=B[(B.sport==sp)&(B.market==mk)&(B.phase=='close')].copy()
   cl=cl[cl.t<cl.canonical_start]
   CC=consensus(cl)[K3+['line','fair','t']].rename(columns={'line':'close_line','fair':'close_fair','t':'close_t'})
   last=Q.groupby(K3).t.transform('max')
   LC=consensus(Q[Q.t==last])[K3+['line','fair','t']].rename(columns={'line':'last_line','fair':'last_fair','t':'last_t'})
   P=P.merge(CC,on=K3,how='left').merge(LC,on=K3,how='left')
   P['open_line']=P.line;P['open_fair']=P.fair
   P['game_key']=P.sport+':'+P.gid
   dt=pd.to_datetime(P.game_date)
   P['season']=(dt.dt.year if sp=='MLB' else np.where(dt.dt.month>=7,dt.dt.year,dt.dt.year-1)).astype(int)
   P['signal_id']=np.arange(len(P)).astype(str)
   P['signal_id']=sp+':'+mk+':'+P.signal_id
   P['execution']='contemporaneous';P['signal_t']=P.t
   settled=settle(P)

   # Fallback closing value when the recorded close is absent or not after entry.
   def add_fallback(D):
    if not len(D):return D
    D=D.copy()
    miss=D.clv.isna()&D.last_t.notna()&(D.last_t>D.t)
    if miss.any():
     z=D.loc[miss].copy()
     cf=shift(z.last_fair.to_numpy(float),sp,mk,z.last_line.to_numpy(float),z.line.to_numpy(float))
     f=z['first'].to_numpy(bool);cf=np.where(f,cf,1-cf)
     sf=np.where(f,z.fair.to_numpy(float),1-z.fair.to_numpy(float))
     D.loc[miss,'clv']=cf-sf
     D.loc[miss,'exec_clv']=cf-z.price.to_numpy(float)
     D.loc[miss,'close_ev']=cf/z.price.to_numpy(float)-1
     diff=z.last_line.to_numpy(float)-z.line.to_numpy(float)
     lc=diff if mk=='Total' else -diff
     D.loc[miss,'line_clv']=np.where(f,lc,-lc)
    return D
   settled=add_fallback(settled)
   out.append(settled)

   # Delayed execution at the first later snapshot of the game-market.
   times={k:np.unique(z.to_numpy(float)) for k,z in Q.groupby('gid',sort=False).t}
   lookupq=Q.set_index(['gid','t','bookmaker'],drop=False)
   amap=A.set_index(['gid','t'])
   for execution,delay in [('next',0),('delay30',1800)]:
    rows=[]
    for r in P.itertuples(index=False):
     ts=times.get(r.gid)
     if ts is None:continue
     if delay==0:j=int(np.searchsorted(ts,r.t,side='right'))
     else:j=int(np.searchsorted(ts,r.t+delay,side='left'))
     if j>=len(ts):continue
     nt=float(ts[j])
     key=(r.gid,nt,r.book)
     if key not in lookupq.index:continue
     q=lookupq.loc[key]
     if not(np.isfinite(q.u) and q.u<=nt and nt-q.u<=600 and nt<q.canonical_start):continue
     d=r._asdict()
     d.update(t=nt,u=float(q.u),line=float(q.line),p1=float(q.p1),p2=float(q.p2),fair=float(q.fair),
              price=float(q.p1 if r.first else q.p2),execution=execution,signal_t=float(r.t),
              canonical_start=float(q.canonical_start))
     d['open_line']=d['line'];d['open_fair']=d['fair']
     d['ref_line']=np.nan;d['ref_fair']=np.nan;d['ref_u']=np.nan
     d['delayed_edge']=np.nan
     if (r.gid,nt) in amap.index:
      a=amap.loc[(r.gid,nt)]
      if abs(float(a.ref_u)-float(q.u))<=600:
       ap=shift1k(float(a.ref_fair),sp,mk,float(a.ref_line),float(q.line))
       d['delayed_edge']=(ap if r.first else 1-ap)-d['price']
       d['ref_line']=float(a.ref_line);d['ref_fair']=float(a.ref_fair);d['ref_u']=float(a.ref_u)
     rows.append(d)
    if rows:
     D=pd.DataFrame(rows)
     D=add_fallback(settle(D))
     assert (D.t>D.signal_t).all()
     out.append(D)
   print('sports',sp,mk,'quotes',len(Q),'signals',len(P),flush=True)
   del Q,F,A,S,Z,P,peers,piv
   gc.collect()
 R=pd.concat(out,ignore_index=True)
 keep=['sport','gid','game_key','game_date','market','book','first','line','price','t','u','canonical_start','fair',
 'ref_line','ref_fair','ref_u','ref_book','sharp_p','edge','line_lag','lag_type','anomaly','season','selection','signal_id',
 'execution','signal_t','delayed_edge','is_opening','result','payout','profit','clv','exec_clv','close_ev','line_clv','close_t']
 for c in keep:
  if c not in R:R[c]=np.nan
 R=R[keep]
 assert (R.t<R.canonical_start).all()
 save16(R,'sports17.parquet')
 audit.update(aud2)
 audit['sports_by_market']={str(k):int(v) for k,v in H.groupby(['sport','market'],observed=True).size().items()}
 return audit

