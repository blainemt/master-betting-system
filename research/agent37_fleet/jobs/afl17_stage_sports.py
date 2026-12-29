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
PROPS=['Receiving','REB','Rushing','PTS','3PM','AST','NHL Points','Passing','Player']
K3=['sport','gid','market']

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

def catread(p,cols=None):
 t=pq.read_table(p,columns=cols)
 d=t.to_pandas(strings_to_categorical=True) if False else t.to_pandas()
 for c in d:
  if pa.types.is_string(t.schema.field(c).type) or pa.types.is_large_string(t.schema.field(c).type):
   d[c]=d[c].astype('category')
 return d

def audit_dates(d,n):
 for c in ['game_date','slate_date_ticket','date_min','date_max']:
  if c in d:
   v=d[c].dropna().astype(str).str[:10]
   bad=int((v>='2026-12-27').sum())
   assert bad==0,(n,c,bad)
   old=CHECKS.get(n+':'+c,dict(rows=0,max=None,rows_ge_2026_12_27=0))
   mx=str(v.max()) if len(v) else None
   CHECKS[n+':'+c]=dict(rows=old['rows']+len(d),max=max([x for x in [old['max'],mx] if x] or [None]) if (old['max'] or mx) else None,rows_ge_2026_12_27=0)
 if 'sport' in d:
  assert set(d.sport.dropna().astype(str).unique())<=set(CORE),(n,set(d.sport.dropna().astype(str).unique()))

def load_all_sports():
 B=normalize(data('books.parquet'))
 audit_dates(B,'books.parquet')
 E=data('events.parquet').copy()
 for c in ['sport','gid','event_id']:E[c]=E[c].astype(str)
 audit_dates(E,'events.parquet')
 cols=['sport','gid','game_date','market','bookmaker','line','p1','p2','t','u','fair','canonical_start']
 U=pd.read_parquet(find('updates.parquet'))
 for c in ['sport','event_id','bookmaker','market']:U[c]=U[c].astype(str)
 audit_dates(U,'updates.parquet')
 B=B.merge(U[['sport','event_id','t','bookmaker','market','u']].drop_duplicates(['sport','event_id','t','bookmaker','market']),
   on=['sport','event_id','t','bookmaker','market'],how='left')
 del U
 G=B[B.canonical_start.notna()].groupby(['sport','gid']).canonical_start.min().rename('base_start').reset_index()
 # Tighten sportsbook starts with canonical Kalshi tipoffs where mapped.
 M=game_mapping()
 C=data('canonical_tipoff_utc.parquet')[['sport','game_key','canonical_tip']]
 MC=M.merge(C,on=['sport','game_key']).groupby(['sport','gid']).canonical_tip.min().rename('kalshi_tip').reset_index()
 G=G.merge(MC,on=['sport','gid'],how='outer')
 G['tip']=G[['base_start','kalshi_tip']].min(axis=1)
 G=G[['sport','gid','tip']]

 EM=pd.concat([B[['sport','event_id','gid','game_date']],E[['sport','event_id','gid','game_date']]],ignore_index=True).drop_duplicates(['sport','event_id'])
 parts=[]
 b=B[B.bookmaker.isin(SHARP+SOFT_EXT)][cols].copy()
 b['source_kind']='books'
 parts.append(b)
 audit=collections.Counter()
 for p in sorted(IN.rglob('pairs_*.parquet')):
  suffix=p.name.split('_')[1]
  up=find('updates_'+suffix)
  d=pd.read_parquet(p,columns=['sport','event_id','t','bookmaker','market','line','game_date','start','p1','p2'])
  for c in ['sport','event_id','t','bookmaker','market']:
   if c!='t':d[c]=d[c].astype(str)
  audit_dates(d,p.name)
  audit['raw_pair_rows']+=len(d)
  d=d[d.bookmaker.isin(SHARP+SOFT_EXT)].copy()
  u=pd.read_parquet(up)
  for c in ['sport','event_id','bookmaker','market']:u[c]=u[c].astype(str)
  audit_dates(u,up.name)
  u=u[u.bookmaker.isin(SHARP+SOFT_EXT)].copy()
  m=u.market_u.to_numpy(float);bk=u.book_u.to_numpy(float)
  u['u']=np.where(np.isfinite(m),m,bk)
  u['t']=u.t.astype(float)
  u=u.sort_values('u',na_position='first').drop_duplicates(['sport','event_id','t','bookmaker','market'])
  d['t']=d.t.astype(float)
  d=d.merge(u[['sport','event_id','t','bookmaker','market','u']],on=['sport','event_id','t','bookmaker','market'],how='left')
  del u
  d=d.drop(columns='game_date').merge(EM,on=['sport','event_id'],how='inner')
  d['canonical_start']=pd.to_numeric(d.start,errors='coerce')
  d['p1']=d.p1.astype(float);d['p2']=d.p2.astype(float)
  d['fair']=d.p1/(d.p1+d.p2)
  d['source_kind']='history'
  d=d[cols+['source_kind']]
  parts.append(d)
  del d
  gc.collect()
  print('loaded',p.name,flush=True)
 H=pd.concat(parts,ignore_index=True);del parts;gc.collect()
 for c in ['sport','gid','game_date','market','bookmaker','source_kind']:H[c]=H[c].astype(str)
 H=H.merge(G,on=['sport','gid'],how='left')
 H['canonical_start']=H[['canonical_start','tip']].min(axis=1)
 H=H.drop(columns='tip')
 audit['combined_rows']=len(H)
 H=H[H.t.notna()&H.canonical_start.notna()&(H.t<H.canonical_start)&H.line.notna()&
     H.p1.between(.001,.999)&H.p2.between(.001,.999)].copy()
 H.loc[~(np.isfinite(H.u)&(H.u<=H.t)),'u']=np.nan
 H['_bal']=(H.fair-.5).abs()
 H['_hasu']=H.u.notna()
 H=H.sort_values(['sport','gid','market','t','bookmaker','_hasu','_bal','line'],ascending=[True,True,True,True,True,False,True,True],kind='stable')
 H=H.drop_duplicates(['sport','gid','market','t','bookmaker']).drop(columns=['_bal','_hasu'])
 audit['pregame_deduplicated_rows']=len(H)
 for c in ['sport','gid','game_date','market','bookmaker','source_kind']:H[c]=H[c].astype('category')
 gc.collect()
 return H,B,dict(audit)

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

if __name__=='__main__':
 a=stage_sports()
 dump(OUT/'sports17_audit.json',dict(audit=a,checks=CHECKS))
