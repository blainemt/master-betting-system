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

import unicodedata
PROPS=['Receiving','REB','Rushing','PTS','3PM','AST','NHL Points','Passing','Player','SOG','Goals','PRA']
K3=['sport','gid','market']
CUT=pd.Timestamp('2026-12-27',tz='America/Los_Angeles').timestamp()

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
    d[c]=d[c].map(lambda x:json.dumps(sorted(x) if isinstance(x,set) else clean(x)) if isinstance(x,(list,dict,set)) else x)
   else:
    types=set(type(x).__name__ for x in nn.head(1000))
    if len(types)>1:d[c]=d[c].map(lambda x:None if pd.isna(x) else str(x))
 d.to_parquet(OUT/n,index=False,compression='zstd')
 print('saved',n,len(d),(OUT/n).stat().st_size,flush=True)

def words16(s):
 if not isinstance(s,str):return []
 s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
 return [w for w in re.sub('[^a-z ]',' ',s).split() if w not in ('jr','sr','ii','iii','iv')]

def implied16(o):
 o=pd.to_numeric(o,errors='coerce').to_numpy(float)
 with np.errstate(all='ignore'):
  return np.where(o<0,-o/(-o+100),np.where(o>0,100/(o+100),np.nan))

def family16(series,isprop=False):
 s=str(series).upper()
 if 'TEAMTOTAL' in s:return 'TeamTotal'
 if s.endswith('TOTAL'):return 'Total'
 if 'SPREAD' in s:return 'Spread'
 if s.endswith('GAME'):return 'ML'
 return 'Player' if isprop else 'Other'

def team_codes(sp,c):
 A=json_aliases();out=set()
 if sp in ['NBA','NHL','NFL','MLB']:
  out.add(str(c))
  for name,v in A['alias'].get(sp,{}).items():
   if v==c and len(name)<=4 and ' ' not in name:out.add(name.upper())
 elif sp in A['abbr']:
  v=A['abbr'][sp].get(c)
  if v:out.add(str(v).upper())
 return out

@lru_cache(maxsize=None)
def codes16(sp,c):return tuple(sorted(team_codes(sp,c)))

def pcode16(ticker):
 b=str(ticker).split('-')
 return b[2] if len(b)>=3 else ''

def prop_line16(ticker):
 b=str(ticker).split('-')
 try:return float(b[-1])-.5 if len(b)>=4 else np.nan
 except:return np.nan

def build_props(meta,em):
 audit=collections.Counter()
 E=data('events.parquet')
 ev={}
 for r in E.itertuples():
  ev[(str(r.sport),str(r.event_id))]=(str(r.gid),str(r.home),str(r.away))
 smap={'player_points':'PTS','player_rebounds':'REB','player_assists':'AST','player_threes':'3PM',
 'player_shots_on_goal':'SOG','player_goals':'Goals','player_pass_yds':'Passing','player_rush_yds':'Rushing',
 'player_reception_yds':'Receiving','player_points_rebounds_assists':'PRA'}
 parts=[]
 f=pq.ParquetFile(find('sharp_event_odds.parquet'))
 for batch in f.iter_batches(batch_size=250000):
  d=batch.to_pandas();audit['sharp_event_odds_rows']+=len(d)
  d=d[d.market.astype(str).str.startswith('player_')].copy()
  audit['player_prop_rows']+=len(d)
  if not len(d):continue
  d['sport']=d.sport.astype(str).str.upper()
  d['t']=ep(d.snapshot_ts);d['ct']=ep(d.commence_time)
  gd=pd.to_datetime(d.ct,unit='s',utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
  ok=d.sport.isin(CORE)&(gd<=MAX)&(d.t<CUT)&(d.t<d.ct)&d.outcome.isin(['Over','Under'])
  audit['excluded_or_nonpregame']+=int((~ok).sum())
  d=d[ok].copy();d['game_date']=gd[ok].to_numpy()
  d['family']=d.market.astype(str).str.replace('_alternate','',regex=False).map(smap)
  d.loc[(d.sport=='NHL')&(d.family=='PTS'),'family']='NHL Points'
  d=d[d.family.notna()&d.player.notna()&d.point.notna()].copy()
  d['imp']=implied16(d.price)
  d=d[d.imp.between(.001,.999)]
  for c in ['sport','event_id','bookmaker','family','outcome','player','game_date']:d[c]=d[c].astype('category')
  parts.append(d[['sport','event_id','bookmaker','family','outcome','player','point','t','imp','game_date']])
 S=pd.concat(parts,ignore_index=True);del parts
 for c in ['sport','event_id','bookmaker','family','outcome','player','game_date']:S[c]=S[c].astype(str)
 audit['bookmakers']=S.bookmaker.value_counts().to_dict()
 keys=['sport','event_id','bookmaker','family','player','point','t']
 O=S[S.outcome=='Over'].groupby(keys,as_index=False).imp.median().rename(columns={'imp':'over'})
 U=S[S.outcome=='Under'].groupby(keys,as_index=False).imp.median().rename(columns={'imp':'under'})
 del S;gc.collect()
 P=O.merge(U,on=keys,how='inner');del O,U
 P=P[(P.over+P.under).between(.95,1.25)].copy()
 P['fair']=P.over/(P.over+P.under)
 audit['two_sided_prop_rows']=len(P)

 # Index contracts by game and family.
 targets=collections.defaultdict(list)
 for r in meta.itertuples():
  if r.family in PROPS and pd.notna(r.gid):
   targets[(str(r.sport),str(r.gid),str(r.family))].append((int(r.k),str(r.ticker),str(r.side)))

 timelines=collections.defaultdict(dict)
 consensus_rows=collections.defaultdict(list)
 matched=set()
 for (sp,eid,fam),g in P.groupby(['sport','event_id','family'],sort=False):
  e=ev.get((str(sp),str(eid)))
  if e is None:continue
  gid,h,aw=e
  tt=targets.get((str(sp),gid,str(fam)))
  if not tt:continue
  teams=list(codes16(str(sp),h))+list(codes16(str(sp),aw))
  players={}
  for pl in g.player.unique():
   w=words16(pl)
   if len(w)<2:continue
   variants={w[0][0]+w[-1],w[0][0]+''.join(w[1:])}
   players[pl]=[re.sub('[^A-Z0-9]','',v.upper()) for v in variants]
  pg={k:z.sort_values('t') for k,z in g.groupby(['player','point'],sort=False)}
  for k,ticker,side in tt:
   pc=pcode16(ticker);line=prop_line16(ticker)
   if not np.isfinite(line):continue
   hits=[]
   for pl,vs in players.items():
    if (pl,line) not in pg:continue
    for team in teams:
     if pc.startswith(team):
      rest=pc[len(team):]
      if any(re.fullmatch(re.escape(v)+r'\d*',rest) for v in vs):
       hits.append(pl);break
   if len(set(hits))!=1:continue
   z=pg[(hits[0],line)]
   matched.add(k)
   for book,bz in z.groupby('bookmaker',sort=False):
    vals=bz.fair.to_numpy(float)
    if side=='no':vals=1-vals
    timelines[k][str(book)]=(bz.t.to_numpy(float),vals)
   audit['matched_contract_sides']+=1
 del P;gc.collect()

 # Existing ticker-level sportsbook sequences; retain as a separate, broader benchmark.
 extra=[]
 for n,tc in [('sportsbook_sequences.parquet','sb_ts'),('crossbook.parquet','sb_ts'),('sportsbook_expanded.parquet','sb_t'),('player_features.parquet',None)]:
  if tc is None:continue
  try:X=data(n)
  except FileNotFoundError:continue
  audit[n+'_rows']=len(X)
  if 'sb_source' in X:audit[n+'_sources']={str(k):int(v) for k,v in X.sb_source.astype(str).value_counts().items()}
  z=X[['sport','game_date','ticker','side','sb_fair']].copy()
  z['t']=ep(X[tc]) if tc=='sb_ts' else pd.to_numeric(X[tc],errors='coerce').to_numpy(float)
  z['source']=X['sb_source'].astype(str) if 'sb_source' in X else n
  extra.append(z)
 X=pd.concat(extra,ignore_index=True)
 X['side']=X.side.astype(str).str.lower()
 X=X[np.isfinite(X.t)&X.sb_fair.between(0,1)&(X.t<CUT)]
 mi={(str(r.ticker),str(r.side)):int(r.k) for r in meta[meta.family.isin(PROPS)].itertuples()}
 X['k']=[mi.get((str(a),str(b)),-1) for a,b in zip(X.ticker,X.side)]
 X=X[X.k>=0].copy()
 audit['supplemental_player_rows']=len(X)
 broad=collections.defaultdict(dict)
 if len(X):
  X=X.groupby(['k','source','t'],as_index=False).sb_fair.median().sort_values('t')
  for (k,src),z in X.groupby(['k','source'],sort=False):
   broad[int(k)][str(src)]=(z.t.to_numpy(float),z.sb_fair.to_numpy(float))
 audit['supplemental_player_contract_sides']=len(broad)
 return dict(timelines),dict(broad),dict(audit)

def prop_move(books,t,tip):
 if not books or not np.isfinite(t):return np.nan,np.nan
 sharp=[];other=[]
 for b,(ts,vs) in books.items():
  j=int(np.searchsorted(ts,min(t,tip) if np.isfinite(tip) else t,side='left')-1)
  if j>=1 and ts[j]>ts[0]:
   item=(float(vs[j]-vs[0]),float(ts[j]))
   if b=='pinnacle':return item
   (sharp if b in SHARP else other).append(item)
 use=sharp if sharp else other
 if not use:return np.nan,np.nan
 return float(np.median([x[0] for x in use])),float(max(x[1] for x in use))

def stage_kalshi():
 audit=collections.Counter()
 M=game_mapping()
 mapping={(str(r.sport),str(r.game_key)):str(r.gid) for r in M.itertuples()}
 E=data('events.parquet').copy()
 for c in ['sport','gid','event_id']:E[c]=E[c].astype(str)
 em={(str(r.sport),str(r.gid)):r for r in E.drop_duplicates(['sport','gid']).itertuples()}
 estart=E.groupby(['sport','gid']).start.min().to_dict()
 C=data('canonical_tipoff_utc.parquet')
 tips={(str(r.sport),str(r.game_key)):float(r.canonical_tip) for r in C.itertuples() if pd.notna(r.canonical_tip)}
 def tipof(sp,g):
  if (sp,g) in tips:return tips[(sp,g)],'canonical'
  gid=mapping.get((sp,g))
  v=estart.get((sp,gid),np.nan)
  return (float(v),'sportsbook_start_fallback') if pd.notna(v) else (np.nan,'missing')

 CT=data('contracts.parquet').copy()
 CT['side']=CT.side.astype(str).str.lower()
 CT=CT[CT.sport.isin(CORE)&CT.hit.isin([0,1])].copy()
 sources=[]
 meta_cols=['sport','game_key','game_date','ticker','side','family','hit']

 # Build unified metadata and integer-indexed quote arrays.
 metas=[CT[meta_cols].copy()]
 supp=[]
 for n in ['crossbook.parquet','player_features.parquet','kalshi.parquet']:
  X=data(n).copy()
  X['side']=X.side.astype(str).str.lower()
  if n=='kalshi.parquet':
   X['family']=X.market.astype(str)
   X['t']=pd.to_numeric(X.t,errors='coerce')
  else:X['t']=ep(X.quote_ts)
  X=X[X.sport.isin(CORE)&X.hit.isin([0,1])].copy()
  metas.append(X[meta_cols])
  supp.append(X)
 L,T=ticket_data()
 L=L.copy().reset_index(drop=True)
 L['side']=L.side.astype(str).str.lower()
 # Restore AFL-15 family to specific prop families for matching.
 series_map={'3PT':'3PM','PTS':'PTS','REB':'REB','AST':'AST','SOG':'SOG','GOAL':'Goals','PASSYDS':'Passing','RSHYDS':'Rushing','RUSHYDS':'Rushing','RECYDS':'Receiving','PRA':'PRA'}
 def ticket_family(r):
  if not bool(r.is_prop):return str(r.family)
  s=str(r.series).upper()
  rest=s[2:] if s.startswith('KX') else s
  if rest.startswith(str(r.sport)):rest=rest[len(str(r.sport)):]
  fam=series_map.get(rest,'Player')
  if r.sport=='NHL' and fam=='PTS':fam='NHL Points'
  return fam
 L['prop_family']=[ticket_family(r) for r in L.itertuples()]
 lm=L[['sport','game_key','game_date','ticker','side','prop_family','hit']].rename(columns={'prop_family':'family'})
 metas.append(lm)
 meta=pd.concat(metas,ignore_index=True)
 for c in ['sport','game_key','game_date','ticker','side','family']:meta[c]=meta[c].astype(str)
 meta=meta.drop_duplicates(['ticker','side']).reset_index(drop=True)
 meta['k']=np.arange(len(meta),dtype=np.int32)
 meta['gid']=[mapping.get((sp,g),np.nan) for sp,g in zip(meta.sport,meta.game_key)]
 tt=[tipof(sp,g) for sp,g in zip(meta.sport,meta.game_key)]
 meta['tipoff']=[x[0] for x in tt];meta['tipoff_source']=[x[1] for x in tt]
 idx=meta[['ticker','side','k']]
 print('metadata',len(meta),flush=True)

 qparts=[]
 def addq(d):
  d=d[['k','t','bid','ask']].copy()
  d=d[d.k.notna()]
  d['k']=d.k.astype(np.int32)
  d['t']=pd.to_numeric(d.t,errors='coerce').astype(float)
  d['bid']=pd.to_numeric(d.bid,errors='coerce').astype(float)
  d['ask']=pd.to_numeric(d.ask,errors='coerce').astype(float)
  tip=meta.tipoff.to_numpy(float)[d.k.to_numpy()]
  ok=np.isfinite(d.t)&(d.t<tip)&(d.t<CUT)&d.ask.between(.01,.99)&d.bid.between(0,.99)&(d.bid<=d.ask+1e-12)
  qparts.append(d.loc[ok].copy())

 cm=CT[['cid','ticker','side']].merge(idx,on=['ticker','side'],how='left')
 cmap=pd.Series(cm.k.to_numpy(),index=cm.cid.to_numpy())
 f=pq.ParquetFile(find('quote_events.parquet'))
 for batch in f.iter_batches(batch_size=400000,columns=['cid','t','bid','ask','src']):
  q=batch.to_pandas();audit['quote_events_rows']+=len(q)
  q=q[q.src.isin([0,2,3,4,5])].copy()
  q['k']=q.cid.map(cmap)
  q['ask']=q.ask.astype(float)/10000;q['bid']=q.bid.astype(float)/10000
  addq(q)
 for n,X in zip(['crossbook','player_features','kalshi'],supp):
  z=X[['ticker','side','t','bid','ask']].merge(idx,on=['ticker','side'],how='left')
  audit[n+'_quote_rows']+=len(z);addq(z)
 del supp;gc.collect()
 Q=pd.concat(qparts,ignore_index=True);del qparts;gc.collect()
 Q=Q.sort_values(['k','t','ask'],ascending=[True,True,False],kind='stable').drop_duplicates(['k','t'],keep='first').reset_index(drop=True)
 audit['unified_pregame_quotes']=len(Q)
 print('quotes',len(Q),flush=True)

 # Sharp game-line timelines, keeping each book separate.
 S=pd.read_parquet(find('sharp_timeline.parquet'))
 audit_dates16(S,'sharp_timeline.parquet')
 S=S[np.isfinite(S.t)&np.isfinite(S.u)&(S.u<=S.t)&(S.t<S.canonical_start)].copy()
 sharp={}
 for key,z in S.sort_values('t').groupby(['sport','gid','market'],sort=False):
  sharp[tuple(map(str,key))]={str(b):(bz.t.to_numpy(float),bz.line.to_numpy(float),bz.fair.to_numpy(float),bz.u.to_numpy(float)) for b,bz in z.groupby('bookmaker',sort=False)}
 del S;gc.collect()

 # Spread context: sharp first, then consensus fallback.
 B=data('books.parquet')
 bs=B[(B.market=='Spread')&(B.game_date>='2026-08-01')&B.t.notna()&(B.t<B.canonical_start)].copy()
 for c in ['sport','gid','market','bookmaker']:bs[c]=bs[c].astype(str)
 AC=consensus(bs,keys=['sport','gid','market','t'])
 spreads={}
 for (sp,gid,mk),z in AC.sort_values('t').groupby(['sport','gid','market'],sort=False):
  spreads[(str(sp),str(gid))]=(z.t.to_numpy(float),z.line.to_numpy(float))
 del bs,AC;gc.collect()
 CACHE.pop('books.parquet',None);CACHE.pop('O',None)

 def spread_at(sp,gid,t,tip):
  if pd.isna(gid) or not np.isfinite(t):return np.nan,np.nan
  limit=min(t,tip) if np.isfinite(tip) else t
  books=sharp.get((sp,str(gid),'Spread'),{})
  order=['pinnacle']+[b for b in books if b!='pinnacle']
  vals=[]
  for b in order:
   if b not in books:continue
   ts,ls,fs,us=books[b]
   j=int(np.searchsorted(ts,limit,side='left')-1)
   if j>=0:
    if b=='pinnacle':return abs(float(ls[j])),float(ts[j])
    vals.append((float(ls[j]),float(ts[j])))
  if vals:return abs(float(np.median([v[0] for v in vals]))),max(v[1] for v in vals)
  z=spreads.get((sp,str(gid)))
  if z is not None:
   j=int(np.searchsorted(z[0],limit,side='left')-1)
   if j>=0:return abs(float(z[1][j])),float(z[0][j])
  return np.nan,np.nan

 K=data('kalshi.parquet')[['ticker','side','market','line','first']].drop_duplicates(['ticker','side'])
 orient={(str(r.ticker),str(r.side)):(str(r.market),float(r.line),bool(r.first)) for r in K.itertuples()}
 def orientation(r):
  if r.family in PROPS:return None
  o=orient.get((str(r.ticker),str(r.side)))
  if o is None and r.family in ['ML','Spread','Total'] and pd.notna(r.gid):
   o=parse_orientation(str(r.sport),str(r.gid),str(r.ticker),str(r.side),str(r.family),em)
  return o

 def game_series(sp,gid,o):
  if o is None or pd.isna(gid):return None
  mk,line,first=o
  books=sharp.get((str(sp),str(gid),str(mk)))
  if not books:return None
  # Build a timeline at every sharp snapshot. Prefer Pinnacle when it has two observations.
  events=np.unique(np.concatenate([v[0] for v in books.values()]))
  per={}
  for b,(ts,ls,fs,us) in books.items():
   p=shift(fs,str(sp),str(mk),ls,np.full(len(ls),line))
   if not first:p=1-p
   per[b]=(ts,p-p[0])
  moves=np.full(len(events),np.nan)
  for j,t in enumerate(events):
   if 'pinnacle' in per:
    ts,mv=per['pinnacle'];i=int(np.searchsorted(ts,t,side='right')-1)
    if i>=1:
     moves[j]=mv[i];continue
   vals=[]
   for b,(ts,mv) in per.items():
    if b=='pinnacle':continue
    i=int(np.searchsorted(ts,t,side='right')-1)
    if i>=1:vals.append(mv[i])
   if vals:moves[j]=float(np.median(vals))
  return events,moves

 props,broad,paudit=build_props(meta,em)
 audit['props']=paudit
 print('props',paudit,flush=True)

 def prop_series(books):
  if not books:return None
  events=np.unique(np.concatenate([v[0] for v in books.values()]))
  mv=np.full(len(events),np.nan)
  for j,t in enumerate(events):
   mv[j]=prop_move(books,float(t)+1e-6,np.inf)[0]
  return events,mv

 series={};game_cache={}
 for r in meta.itertuples():
  if r.family in PROPS:
   z=prop_series(props.get(int(r.k)))
  else:
   o=orientation(r)
   ck=(str(r.sport),str(r.gid),o)
   if ck not in game_cache:game_cache[ck]=game_series(r.sport,r.gid,o)
   z=game_cache[ck]
  if z is not None:series[int(r.k)]=z
 print('steam series',len(series),flush=True)

 def at(z,t):
  if z is None or not np.isfinite(t):return np.nan,np.nan
  ts,mv=z
  j=int(np.searchsorted(ts,t,side='left')-1)
  if j<0:return np.nan,np.nan
  return float(mv[j]),float(ts[j])

 # Player features and schedule-derived back-to-backs.
 A=data('player_features.parquet').copy()
 A['ft']=ep(A.quote_ts)
 A=A[A.family.isin(PROPS)].copy()
 A['player']=[pcode16(t) for t in A.ticker]
 feat={}
 for key,z in A.sort_values('ft').groupby(['sport','game_key','player'],sort=False):
  feat[tuple(map(str,key))]=z

 team_days=collections.defaultdict(set)
 for r in E.drop_duplicates(['sport','gid']).itertuples():
  day=str(r.game_date)
  if pd.notna(r.start):
   day=pd.Timestamp(float(r.start),unit='s',tz='UTC').tz_convert('America/New_York').strftime('%Y-%m-%d')
  team_days[str(r.sport)].add((str(r.home),day))
  team_days[str(r.sport)].add((str(r.away),day))

 def player_context(sp,g,gid,ticker,t,day):
  pc=pcode16(ticker)
  starter=np.nan;b2b=np.nan;minutes=np.nan;ft=np.nan
  z=feat.get((str(sp),str(g),pc))
  if z is not None and np.isfinite(t):
   zz=z[(z.ft<t)&z.history_date.notna()]
   if len(zz):
    zz=zz[zz.history_date.astype(str)<str(day)]
   if len(zz):
    a=zz.iloc[-1]
    starter=float(a.starter_rate10) if pd.notna(a.starter_rate10) else np.nan
    b2b=float(a.is_b2b) if pd.notna(a.is_b2b) else np.nan
    minutes=float(a.min_mean10) if pd.notna(a.min_mean10) else np.nan
    ft=float(a.ft)
  if not np.isfinite(b2b) and pd.notna(gid):
   e=em.get((str(sp),str(gid)))
   if e is not None:
    hits=[]
    for team in [str(e.home),str(e.away)]:
     for c in codes16(str(sp),team):
      if pc.startswith(c):hits.append((len(c),team))
    if hits:
     team=sorted(hits,reverse=True)[0][1]
     gd=str(e.game_date)
     if pd.notna(e.start):gd=pd.Timestamp(float(e.start),unit='s',tz='UTC').tz_convert('America/New_York').strftime('%Y-%m-%d')
     prev=(pd.Timestamp(gd)-pd.Timedelta(days=1)).strftime('%Y-%m-%d')
     b2b=float((team,prev) in team_days[str(sp)])
  return starter,b2b,minutes,ft

 # Quote index boundaries.
 qk=Q.k.to_numpy(np.int32);qt=Q.t.to_numpy(float);qa=Q.ask.to_numpy(float);qb=Q.bid.to_numpy(float)
 starts=np.searchsorted(qk,np.arange(len(meta)),side='left')
 ends=np.searchsorted(qk,np.arange(len(meta)),side='right')

 board=[]
 for r in meta.itertuples():
  k=int(r.k);a,b=int(starts[k]),int(ends[k])
  if b<=a or r.hit not in [0,1]:continue
  # Match AFL-15: latest valid pregame quote, then retain asks >= .80.
  j=b-1
  while j>=a and not (.02<=qa[j]<=.98):j-=1
  if j<a or qa[j]<.80-1e-12:continue
  t=float(qt[j]);sp=str(r.sport);g=str(r.game_key)
  mv,st=at(series.get(k),t)
  spread,spreadt=spread_at(sp,r.gid,t,float(r.tipoff))
  isprop=r.family in PROPS
  starter=b2b=minutes=ft=np.nan
  bm=np.nan;bt=np.nan
  if isprop:
   starter,b2b,minutes,ft=player_context(sp,g,r.gid,r.ticker,t,r.game_date)
   bm,bt=prop_move(broad.get(k),t,float(r.tipoff))
  board.append(dict(sport=sp,game_key=g,game_date=str(r.game_date),ticker=str(r.ticker),side=str(r.side),
   family=str(r.family),hit=float(r.hit),gid=r.gid,tipoff=float(r.tipoff),tipoff_source=r.tipoff_source,
   t=t,ask=float(qa[j]),bid=float(qb[j]),steam=mv,steam_t=st,pre_spread=spread,pre_spread_t=spreadt,
   starter_rate10=starter,is_b2b=b2b,min_mean10=minutes,feature_t=ft,broad_prop_move=bm,broad_prop_t=bt,
   player=pcode16(r.ticker) if isprop else '',
   leg_type=('player_yes' if r.side=='yes' else 'player_no') if isprop else
      ('game_team' if r.family in ['ML','Spread','TeamTotal'] else 'game_total')))
 BD=leg_returns(pd.DataFrame(board))
 print('board',len(BD),flush=True)

 # Ticket legs at actual placement time.
 mk={(str(r.ticker),str(r.side)):int(r.k) for r in meta.itertuples()}
 L=L.drop_duplicates(['combo','ticker','side']).sort_values(['combo','leg_idx'],kind='stable').reset_index(drop=True)
 rows=[]
 for r in L.itertuples():
  sp=str(r.sport);g=str(r.game_key);gid=mapping.get((sp,g),np.nan)
  tip=float(r.canonical_tip) if pd.notna(r.canonical_tip) else np.nan
  t=float(r.placed_t) if pd.notna(r.placed_t) else np.nan
  k=mk.get((str(r.ticker),str(r.side)))
  confirmed=bool(np.isfinite(t) and np.isfinite(tip) and t<tip and not (
    bool(r.leg_live_placement) if pd.notna(r.leg_live_placement) else False) and not (
    bool(r.live) if pd.notna(r.live) else False) and str(r.timing)!='in_game')
  mv=st=spread=spreadt=starter=b2b=minutes=ft=bm=bt=np.nan
  if confirmed:
   mv,st=at(series.get(k),t)
   spread,spreadt=spread_at(sp,gid,t,tip)
   if bool(r.is_prop):
    starter,b2b,minutes,ft=player_context(sp,g,gid,r.ticker,t,r.game_date)
    bm,bt=prop_move(broad.get(k),t,tip)
  rows.append(dict(combo=str(r.combo),leg_idx=int(r.leg_idx),sport=sp,game_key=g,game_date=str(r.game_date),
   ticker=str(r.ticker),side=str(r.side),family=str(r.prop_family),hit=float(r.hit) if pd.notna(r.hit) else np.nan,
   gid=gid,tipoff=tip,tipoff_source=str(r.tipoff_source),t=t,ask=float(r.ask) if pd.notna(r.ask) else np.nan,
   steam=mv,steam_t=st,pre_spread=spread,pre_spread_t=spreadt,starter_rate10=starter,is_b2b=b2b,
   min_mean10=minutes,feature_t=ft,broad_prop_move=bm,broad_prop_t=bt,
   player=(str(r.player) if str(r.player) not in ['','nan','None'] else pcode16(r.ticker)) if bool(r.is_prop) else '',
   leg_type=str(r.leg_type),pregame=confirmed))
 TL=leg_returns(pd.DataFrame(rows))
 T=T.copy();T['combo']=T.combo.astype(str)
 assert len(T)==574 and T.combo.nunique()==574
 for name,D in [('board',BD),('tickets',TL)]:
  for c in ['steam_t','pre_spread_t','feature_t','broad_prop_t']:
   ok=D[c].notna()
   assert (D.loc[ok,c]<D.loc[ok,'t']).all(),(name,c)
 save16(BD,'board16.parquet');save16(TL,'ticket_legs16.parquet');save16(T,'tickets16.parquet')

 # Track 3: first qualifying quote for each threshold, spread filter and price bucket.
 trades=[]
 buckets=[('all',.05,.95),('0.05-0.25',.05,.25),('0.25-0.50',.25,.50),('0.50-0.80',.50,.80),('0.80-0.95',.80,.95)]
 for r in meta.itertuples():
  k=int(r.k);z=series.get(k)
  if z is None or r.hit not in [0,1]:continue
  a,b=int(starts[k]),int(ends[k])
  if b<=a:continue
  ts=qt[a:b];asks=qa[a:b];bids=qb[a:b];spds=asks-bids
  st,mv=z
  jj=np.searchsorted(st,ts,side='left')-1
  moves=np.where(jj>=0,mv[np.maximum(jj,0)],np.nan)
  if not np.any(moves>=.02-1e-12):continue
  close_mid=float((asks[-1]+bids[-1])/2);close_t=float(ts[-1])

  def emit(j,th,sf,bucket,execution,signal_j):
   ask=float(asks[j]);t=float(ts[j])
   cost=ask+.07*ask*(1-ask)
   hit=float(r.hit)
   payout=hit/cost
   clv=close_mid-(ask+float(bids[j]))/2 if close_t>t else np.nan
   trades.append((str(r.sport),str(r.game_key),str(r.game_date),str(r.ticker),str(r.side),str(r.family),
    th,sf,bucket,execution,t,float(ts[signal_j]),float(st[jj[signal_j]]),float(r.tipoff),
    ask,float(bids[j]),float(moves[signal_j]),hit,cost,payout,payout-1,clv,
    close_mid-cost if close_t>t else np.nan,close_mid/cost-1 if close_t>t else np.nan))

  for th in [.02,.03,.04,.05]:
   for sf in [.03,.05]:
    base=(moves>=th-1e-12)&(spds<=sf+1e-12)&(asks>=.05-1e-12)&(asks<=.95+1e-12)
    if not base.any():continue
    for bi,(bucket,lo,hi) in enumerate(buckets):
     upper=(asks<=hi+1e-12) if bucket in ['all','0.80-0.95'] else (asks<hi-1e-12)
     mask=base&(asks>=lo-1e-12)&upper
     w=np.flatnonzero(mask)
     if not len(w):continue
     j=int(w[0])
     emit(j,th,sf,bucket,'contemporaneous',j)
     for execution,delay in [('next',0),('delay5',300),('delay15',900)]:
      dj=j+1 if delay==0 else int(np.searchsorted(ts,ts[j]+delay,side='left'))
      if dj<=j:dj=j+1
      if dj>=len(ts):continue
      if not(.05-1e-12<=asks[dj]<=.95+1e-12 and spds[dj]<=sf+1e-12):continue
      emit(dj,th,sf,bucket,execution,j)
 cols=['sport','game_key','game_date','ticker','side','family','threshold','spread_filter','bucket','execution','t','signal_t','steam_t','tipoff',
 'ask','bid','steam','hit','cost','payout','profit','clv','exec_clv','close_ev']
 TR=pd.DataFrame(trades,columns=cols)
 TR['result']=np.where(TR.hit==1,1,-1)
 assert ((TR.steam_t<TR.signal_t)&(TR.signal_t<TR.tipoff)&(TR.t<TR.tipoff)).all()
 save16(TR,'kalshi_trades16.parquet')
 audit['metadata_contracts']=len(meta);audit['contracts_with_steam_series']=len(series)
 return dict(audit)

def audit_dates16(d,n):
 v=d.game_date.dropna().astype(str).str[:10]
 bad=int((v>='2026-12-27').sum());assert bad==0
 CHECKS[n+':game_date']=dict(rows=len(d),max=str(v.max()) if len(v) else None,rows_ge_2026_12_27=bad)
def build_sharp_timeline16():
 B=opening()
 b=B[(B.game_date>='2026-08-01')&B.bookmaker.isin(SHARP)].copy()
 H=history()
 h=H[(H.game_date>='2026-08-01')&H.bookmaker.isin(SHARP)].copy()
 cols=['sport','gid','game_date','market','bookmaker','line','fair','t','u','canonical_start']
 S=pd.concat([b[cols],h[cols]],ignore_index=True)
 S=S[S.t.notna()&(S.t<S.canonical_start)].copy()
 S=S.sort_values('u',na_position='last').drop_duplicates(['sport','gid','market','bookmaker','t'])
 tmp=Path('/tmp/afl16_generated');tmp.mkdir(exist_ok=True)
 S.to_parquet(tmp/'sharp_timeline.parquet',index=False)
 global find
 original=find
 def find2(n):
  if n=='sharp_timeline.parquet':return tmp/n
  return original(n)
 find=find2
 print('sharp timeline',len(S),flush=True)

if __name__=='__main__':
 build_sharp_timeline16()
 a=stage_kalshi()
 dump(OUT/'kalshi_stage_audit.json',dict(audit=a,checks=CHECKS))
