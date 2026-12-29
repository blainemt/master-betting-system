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
