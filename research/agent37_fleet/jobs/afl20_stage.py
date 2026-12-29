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

import gzip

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

def build_props20(meta):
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
 P['vig']=P.over+P.under-1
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
   entry=dict(player=str(hits[0]),line=float(line),books={})
   for book,bz in z.groupby('bookmaker',sort=False):
    vals=bz.fair.to_numpy(float)
    if side=='no':vals=1-vals
    entry['books'][str(book)]=(bz.t.to_numpy(float),vals,bz.vig.to_numpy(float))
   timelines[k]=entry
   audit['matched_contract_sides']+=1
 return dict(timelines),P,dict(audit)


def main20():
 audit={}
 M=game_mapping()
 mapping={(str(r.sport),str(r.game_key)):str(r.gid) for r in M.itertuples()}
 C=data('canonical_tipoff_utc.parquet')
 tips={(str(r.sport),str(r.game_key)):float(r.canonical_tip) for r in C.itertuples() if pd.notna(r.canonical_tip)}
 CT=data('contracts.parquet').copy();CT['side']=CT.side.astype(str).str.lower()
 CT=CT[CT.sport.isin(CORE)&CT.hit.isin([0,1])].copy()
 meta_cols=['sport','game_key','game_date','ticker','side','family','hit']
 metas=[CT[meta_cols].copy()];supp=[]
 for n in ['crossbook.parquet','player_features.parquet','kalshi.parquet']:
  X=data(n).copy();X['side']=X.side.astype(str).str.lower()
  if n=='kalshi.parquet':
   X['family']=X.market.astype(str);X['t']=pd.to_numeric(X.t,errors='coerce')
  else:X['t']=ep(X.quote_ts)
  X=X[X.sport.isin(CORE)&X.hit.isin([0,1])].copy()
  metas.append(X[meta_cols]);supp.append(X)
 L0,T0=ticket_data();L0=L0.copy().reset_index(drop=True);L0['side']=L0.side.astype(str).str.lower()
 series_map={'3PT':'3PM','PTS':'PTS','REB':'REB','AST':'AST','SOG':'SOG','GOAL':'Goals','PASSYDS':'Passing','RSHYDS':'Rushing','RUSHYDS':'Rushing','RECYDS':'Receiving','PRA':'PRA'}
 def ticket_family(r):
  if not bool(r.is_prop):return str(r.family)
  s=str(r.series).upper();rest=s[2:] if s.startswith('KX') else s
  if rest.startswith(str(r.sport)):rest=rest[len(str(r.sport)):]
  fam=series_map.get(rest,'Player')
  if r.sport=='NHL' and fam=='PTS':fam='NHL Points'
  return fam
 L0['prop_family']=[ticket_family(r) for r in L0.itertuples()]
 metas.append(L0[['sport','game_key','game_date','ticker','side','prop_family','hit']].rename(columns={'prop_family':'family'}))
 meta=pd.concat(metas,ignore_index=True)
 for c in ['sport','game_key','game_date','ticker','side','family']:meta[c]=meta[c].astype(str)
 meta=meta.drop_duplicates(['ticker','side']).reset_index(drop=True)
 meta['k']=np.arange(len(meta),dtype=np.int32)
 meta['gid']=[mapping.get((sp,g),np.nan) for sp,g in zip(meta.sport,meta.game_key)]
 meta['tipoff']=[tips.get((sp,g),np.nan) for sp,g in zip(meta.sport,meta.game_key)]
 props,P,paudit=build_props20(meta)
 audit.update(paudit);print('props matched',paudit,flush=True)
 ks=set(props)
 idx=meta.loc[meta.k.isin(ks),['ticker','side','k']]
 qparts=[]
 def addq(d):
  d=d[['k','t','bid','ask']].copy();d=d[d.k.notna()]
  d['k']=d.k.astype(np.int32)
  for c in ['t','bid','ask']:d[c]=pd.to_numeric(d[c],errors='coerce').astype(float)
  qparts.append(d)
 cm=CT[['cid','ticker','side']].merge(idx,on=['ticker','side'],how='inner')
 cmap=dict(zip(cm.cid,cm.k))
 f=pq.ParquetFile(find('quote_events.parquet'))
 for batch in f.iter_batches(batch_size=400000,columns=['cid','t','bid','ask','src']):
  q=batch.to_pandas();q=q[q.src.isin([0,2,3,4,5])&q.cid.isin(cmap)].copy()
  q['k']=q.cid.map(cmap);q['ask']=q.ask.astype(float)/10000;q['bid']=q.bid.astype(float)/10000
  addq(q)
 for X in supp:
  addq(X[['ticker','side','t','bid','ask']].merge(idx,on=['ticker','side'],how='inner'))
 Q=pd.concat(qparts,ignore_index=True);del qparts,supp;gc.collect()
 Q=Q[np.isfinite(Q.t)&Q.ask.between(.01,.99)&Q.bid.between(0,.99)&(Q.bid<=Q.ask+1e-12)]
 Q=Q.sort_values(['k','t','ask'],ascending=[True,True,False],kind='stable').drop_duplicates(['k','t'])
 qg={int(k):g for k,g in Q.groupby('k',sort=False)}
 rows=[];ac=collections.Counter()
 for r in meta[meta.k.isin(ks)].itertuples():
  k=int(r.k)
  if not np.isfinite(r.tipoff):ac['matched_without_canonical_tipoff']+=1;continue
  if k not in qg:ac['matched_without_quotes']+=1;continue
  books=props[k]
  for q in qg[k].itertuples():
   t=float(q.t)
   if not(t<r.tipoff and t<CUT):ac['quotes_not_pregame']+=1;continue
   vals=[]
   for book,z in books['books'].items():
    j=int(np.searchsorted(z[0],t,side='right')-1)
    if j>=0:
     bt=float(z[0][j]);assert bt<=t<r.tipoff
     vals.append((book,bt,float(z[1][j]),float(z[2][j])))
   if not vals:ac['quotes_before_any_sportsbook']+=1;continue
   # Contemporaneous consensus: retain books observed within 30 minutes of the latest available sportsbook snapshot.
   latest=max(v[1] for v in vals)
   vals=[v for v in vals if v[1]>=latest-1800]
   fair=float(np.median([v[2] for v in vals]))
   sharp=None
   for b in ['pinnacle','circasports','circa','bookmaker','bookmakereu','lowvig','betonlineag']:
    hitb=[v for v in vals if v[0]==b]
    if hitb:sharp=hitb[0];break
   minvig=sorted(vals,key=lambda v:(v[3],-v[1],v[0]))[0]
   if sharp is None:sharp=minvig
   ask=float(q.ask)
   rows.append(dict(sport=r.sport,game_key=r.game_key,gid=str(r.gid),game_date=r.game_date,ticker=r.ticker,side=r.side,
    family=r.family,player=books['player'],line=books['line'],hit=float(r.hit) if pd.notna(r.hit) else np.nan,
    t=t,tipoff=float(r.tipoff),sb_t=latest,sb_t_min=min(v[1] for v in vals),ask=ask,bid=float(q.bid),
    bid_ask_spread=ask-float(q.bid),cost=ask+.07*ask*(1-ask),sb_consensus_fair=fair,
    sharpest_available_fair=sharp[2],min_vig_book_fair=minvig[2],sharp_book=sharp[0],min_vig_book=minvig[0],
    min_vig=minvig[3],n_books=len(vals)))
 X=pd.DataFrame(rows)
 assert len(X)>0
 assert ((X.sb_t_min<=X.sb_t)&(X.sb_t<=X.t)&(X.t<X.tipoff)).all()
 audit['quote_exclusions']=dict(ac)
 audit['causal_quote_rows']=len(X)
 audit['causal_contract_sides']=int(X[['ticker','side']].drop_duplicates().shape[0])
 audit['causal_by_sport']=X.drop_duplicates(['ticker','side']).sport.value_counts().to_dict()
 audit['age_minutes_quantiles']={str(q):float(((X.t-X.sb_t)/60).quantile(q)) for q in [.1,.25,.5,.75,.9]}
 save16(X,'props20.parquet')

 # Tickets and frozen AFL-19 decisions.
 T=data('tickets19.parquet').copy();L=data('ticket_legs19.parquet').copy()
 G=pd.read_csv(find('all_ticket_gate_decisions.csv'))
 T['combo']=T.combo.astype(str);L['combo']=L.combo.astype(str);G['combo']=G.combo.astype(str)
 assert len(T)==574 and len(G)==574 and T.combo.is_unique and G.combo.is_unique
 T=T.merge(G[['combo','forward265','dec26','enhanced_skip','abcd_skip']],on='combo',validate='one_to_one')
 for c in ['forward265','dec26','enhanced_skip','abcd_skip']:
  assert T[c].isin([True,False]).all();T[c]=T[c].astype(bool)
 parent={}
 def root(x):
  parent.setdefault(x,x)
  while parent[x]!=x:
   parent[x]=parent[parent[x]];x=parent[x]
  return x
 B=pd.read_parquet(find('board19.parquet'),columns=['sport','game_key','gid','game_date'])
 assert (B.game_date.dropna().astype(str).str[:10]<=MAX).all()
 for D in [B,L]:
  for sp,g,gid in D[['sport','game_key','gid']].drop_duplicates().itertuples(index=False):
   a=root('g:'+str(g))
   if pd.notna(gid):
    b=root(str(sp)+':gid:'+str(gid))
    if a!=b:parent[a]=b
 L['cluster_game']=[root('g:'+str(g)) for g in L.game_key]
 groups={c:g for c,g in L.groupby('combo',sort=False)}
 for c in T.combo:
  root('ticket:'+c)
  if c in groups:
   for g in groups[c].cluster_game:
    a=root('ticket:'+c);b=root(g)
    if a!=b:parent[a]=b
 T['cluster_game']=[root('ticket:'+str(c)) for c in T.combo]
 T['sport']=np.where(T.sports.astype(str).str.contains('NCAAB'),'NCAAB','CORE5')
 T['placed_date']=[pd.Timestamp(t,unit='s',tz='UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d') if pd.notna(t) else str(d) for t,d in zip(T.placed_t,T.date_min)]
 T['eval_date']=[min(a,str(b)) for a,b in zip(T.placed_date,T.date_min)]
 T['game_date']=T.eval_date
 T['payout']=T.pnl+T.stake
 T['all_pregame']=[bool(c in groups and groups[c].pregame.fillna(False).astype(bool).all()) for c in T.combo]

 recs=collections.defaultdict(list)
 with gzip.open(find('multipliers20.jsonl.gz'),'rt') as f:
  for line in f:
   z=json.loads(line);assert z['game_date']<=MAX;recs[z['combo']].append(z)
 def priority(z):
  return {'combo_fill':0,'accept_fill':0,'combo_placed':0,'accept_fill_reconstructed':1,'leg_grades':3,'settlement':4,'close':4}.get(z['row_type'],2)
 rf={}
 for n in ['rfq_fills.parquet','rfq_features.parquet']:
  R=pd.read_parquet(find(n))
  for c in ['date','max_game_date']:
   if c in R:assert (R[c].dropna().astype(str).str[:10]<=MAX).all(),(n,c)
  for z in R.to_dict('records'):
   for key in [z.get('combo'),z.get('key')]:
    if isinstance(key,str) and key and key not in rf and pd.notna(z.get('posted_mult')):
     rf[key]=(float(z['posted_mult']),str(z.get('posted_source')))
 pm=[];ps=[]
 for r in T.itertuples():
  m={}
  for z in sorted(recs.get(r.combo,[]),key=priority):
   for k,v in z.items():
    if k not in m:m[k]=v
  v=np.nan;src='missing'
  if 'posted_mult' in m:v=m['posted_mult'];src='posted_mult'
  elif 'prod_ask' in m:v=1/m['prod_ask'];src='1/prod_ask'
  elif 'ask_joint' in m:v=1/m['ask_joint'];src='1/ask_joint'
  elif r.combo in rf:v,src=rf[r.combo];src='rfq_archive:'+src
  elif 'reconstructed_posted' in m:v=m['reconstructed_posted'];src='reconstructed_leg_asks'
  elif r.combo in groups:
   a=pd.to_numeric(groups[r.combo].ask,errors='coerce')
   if len(a)>=int(r.n_legs) and a.between(.000001,1).all():
    p=float(np.prod(a.to_numpy(float)))
    if p>0:v=1/p;src='reconstructed_staged_leg_asks'
  pm.append(float(v));ps.append(src)
 T['posted_mult']=pm;T['posted_source']=ps
 T['n_legs']=pd.to_numeric(T.n_legs,errors='coerce')
 T['n_legs']=T.n_legs.fillna(T.combo.map({c:len(g) for c,g in groups.items()}))
 audit['ticket_multiplier_sources']=T.posted_source.value_counts().to_dict()
 audit['ticket_missing_placement']=int(T.placed_t.isna().sum())
 audit['ticket_duplicate_placement_timestamps']=int(T.loc[T.placed_t.notna()].duplicated(['placed_date','placed_t'],keep=False).sum())
 audit['ticket_leg_counts']=dict(tickets=len(T),legs=len(L),forward=int(T.forward265.sum()),dec26=int(T.dec26.sum()))
 save16(T,'tickets20.parquet')
 save16(L[['combo','leg_idx','sport','game_key','cluster_game','game_date','ticker','side','hit','ask','pregame']].copy(),'ticket_legs20.parquet')
 for n in ['props20.parquet','tickets20.parquet','ticket_legs20.parquet']:
  d=pd.read_parquet(OUT/n)
  for c in ['game_date','date_min','date_max','placed_date','eval_date']:
   if c in d:
    v=d[c].dropna().astype(str).str[:10];bad=int((v>='2026-12-27').sum());assert bad==0
    CHECKS[n+':'+c]=dict(rows=len(d),max=str(v.max()) if len(v) else None,rows_ge_2026_12_27=bad)
 dump(OUT/'stage_audit20.json',dict(audit=audit,checks=CHECKS))
 print(json.dumps(clean(audit)),flush=True)

if __name__=='__main__':main20()
