#!/usr/bin/env python3
"""AFL-14 opening-line and CLV audit. Research/paper only. Cutoff 2026-12-26."""
import os,sys,json,math,argparse,collections,warnings,bisect,time
from pathlib import Path
import numpy as np,pandas as pd
from scipy import stats,optimize
warnings.filterwarnings('ignore')

IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'))
OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'));OUT.mkdir(parents=True,exist_ok=True)
MAX='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
SIG={'NFL':{'Total':13.5,'Spread':13.5},'NBA':{'Total':18.,'Spread':12.},
 'NHL':{'Total':2.3,'Spread':2.3},'NCAAF':{'Total':16.,'Spread':16.},
 'NCAAB':{'Total':16.,'Spread':11.},'MLB':{'Total':4.5,'Spread':4.4}}
SHARP=['pinnacle','circasports','circa','bookmaker','bookmakereu','betonlineag','lowvig']
SOFT=['draftkings','fanduel','betmgm','williamhill_us','caesars','fanatics','betrivers','espnbet']
LEDGER=[];FOLDS=[];CACHE={};SHARD=-1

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

def data(n):
 if n not in CACHE:
  d=pd.read_parquet(find(n))
  if 'game_date' in d:
   d['game_date']=d.game_date.astype(str).str[:10]
   d=d[d.game_date<=MAX].copy()
   assert int((d.game_date>='2026-12-27').sum())==0
  if 'sport' in d:
   assert set(d.sport.dropna())<=set(CORE),(n,set(d.sport.dropna()))
  CACHE[n]=d.reset_index(drop=True)
 return CACHE[n]

def sigma(sp,mk):
 return SIG.get(sp,{}).get(mk,10.)

def shift(p,sp,mk,from_line,to_line):
 """Translate first-side probability from one line to another."""
 p=np.asarray(p,float);a=np.asarray(from_line,float);b=np.asarray(to_line,float)
 if mk=='ML':return np.clip(p,1e-5,1-1e-5)+0*a+0*b
 adv=(a-b) if mk=='Total' else (b-a)
 z=stats.norm.ppf(np.clip(p,1e-5,1-1e-5))
 out=stats.norm.cdf(z+adv/sigma(sp,mk))
 out=np.where(np.isclose(a,b),p,out)
 return np.where(np.isfinite(p)&np.isfinite(a)&np.isfinite(b),out,np.nan)

def shift1(p,sp,mk,a,b):
 if not (np.isfinite(p) and np.isfinite(a) and np.isfinite(b)):return np.nan
 if mk=='ML' or abs(a-b)<1e-9:return float(p)
 adv=(a-b) if mk=='Total' else (b-a)
 p=min(max(float(p),1e-5),1-1e-5)
 return float(stats.norm.cdf(stats.norm.ppf(p)+adv/sigma(sp,mk)))

def season_of(sp,dates):
 d=pd.to_datetime(pd.Series(dates).reset_index(drop=True))
 if sp=='MLB':return d.dt.year.to_numpy()
 return np.where(d.dt.month>=7,d.dt.year,d.dt.year-1)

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
 if not len(D) or col not in D:return dict(n=0,mean=None,t_game=None,t_date=None,p=None)
 y=pd.to_numeric(D[col],errors='coerce').to_numpy(float)
 ok=np.isfinite(y);d=D.loc[ok];y=y[ok]
 if not len(y):return dict(n=0,mean=None,t_game=None,t_date=None,p=None)
 m=float(y.mean());inf=(y-m)/len(y)
 tg,pg=cluster(m,inf,d.game_key);td,pd_=cluster(m,inf,d.game_date)
 return dict(n=int(len(y)),mean=m,t_game=tg,t_date=td,
   p=max(pg,pd_) if pg is not None and pd_ is not None else None,
   positive_share=float((y>0).mean()))

def record(D,track,family,label,sport,market,primary=False,kind='strategy',extra=None):
 D=D.copy().reset_index(drop=True) if D is not None else pd.DataFrame()
 if len(D):
  assert (D.game_date.astype(str)>='2026-12-27').sum()==0
  D=D[np.isfinite(D.profit.to_numpy(float))].reset_index(drop=True)
 hyp=f'{family}|{label}'
 row=dict(version='AFL-14',track=track,shard=SHARD,family=family,hypothesis=hyp,sport=sport,market=market,
   kind=kind,primary=bool(primary),forward=True,shadow=bool(sport=='NCAAB'),
   n=int(len(D)),games=0,dates=0,roi=None,effect=None,t_game=None,t_date=None,p_game=None,p_date=None,
   p_conservative=None,ex_top=None,lodo_min=None,lodo_max=None,first_half_roi=None,second_half_roi=None,
   hit_rate=None,profit=None,clv_n=0,clv_pp=None,clv_t_game=None,clv_t_date=None,clv_p=None,
   line_clv=None,line_clv_t_game=None,line_clv_t_date=None,close_ev=None,max_game_date=None)
 if len(D):
  y=D.profit.to_numpy(float);n=len(y);m=float(y.mean())
  tg,pg=cluster(m,(y-m)/n,D.game_key);td,pd_=cluster(m,(y-m)/n,D.game_date)
  top=int(np.argmax(D.payout.to_numpy(float)))
  keep=np.ones(n,bool);keep[top]=False
  dates=sorted(D.game_date.unique())
  first=D.game_date.isin(dates[:len(dates)//2]).to_numpy()
  agg=D.groupby('game_date').profit.agg(['sum','size'])
  lodo=((y.sum()-agg['sum'])/(n-agg['size'])).replace([np.inf,-np.inf],np.nan).dropna()
  c=meanstats(D,'clv');l=meanstats(D,'line_clv');ce=meanstats(D,'close_ev')
  row.update(games=int(D.game_key.nunique()),dates=int(len(dates)),roi=m,effect=m,t_game=tg,t_date=td,
   p_game=pg,p_date=pd_,p_conservative=max(pg,pd_) if pg is not None and pd_ is not None else None,
   ex_top=float(y[keep].mean()) if n>1 else None,
   lodo_min=float(lodo.min()) if len(lodo) else None,lodo_max=float(lodo.max()) if len(lodo) else None,
   first_half_roi=float(y[first].mean()) if first.any() else None,
   second_half_roi=float(y[~first].mean()) if (~first).any() else None,
   hit_rate=float((D.result==1).mean()),profit=float(y.sum()),
   clv_n=c['n'],clv_pp=None if c['mean'] is None else 100*c['mean'],clv_t_game=c['t_game'],clv_t_date=c['t_date'],clv_p=c['p'],
   line_clv=l['mean'],line_clv_t_game=l['t_game'],line_clv_t_date=l['t_date'],close_ev=ce['mean'],
   max_game_date=str(D.game_date.max()),shadow=bool(sport=='NCAAB' or (D.sport=='NCAAB').any()))
 if extra:row.update(extra)
 LEDGER.append(row)
 return row

def diagnostic(D,track,family,label,sport,market,col,scale=1.):
 c=meanstats(D,col)
 row=dict(version='AFL-14',track=track,shard=SHARD,family=family,hypothesis=f'{family}|{label}',
  sport=sport,market=market,kind='diagnostic',primary=False,forward=True,shadow=bool(sport=='NCAAB'),
  n=c['n'],games=0,dates=0,roi=None,effect=None if c['mean'] is None else c['mean']*scale,
  t_game=c['t_game'],t_date=c['t_date'],p_conservative=c['p'],ex_top=None,max_game_date=None)
 if len(D):
  z=D[np.isfinite(pd.to_numeric(D[col],errors='coerce'))]
  row.update(games=int(z.game_key.nunique()),dates=int(z.game_date.nunique()),
    max_game_date=str(z.game_date.max()) if len(z) else None)
 LEDGER.append(row)
 return row

def consensus(Q):
 """Modal line and median two-sided prices; selected prices are actual quotes nearest the median."""
 if not len(Q):
  return pd.DataFrame(columns=['sport','gid','game_key','game_date','market','line','p1','p2','fair','t','book1','book2','n_books','source'])
 Q=Q.copy()
 k=['sport','gid','market']
 cnt=Q.groupby(k+['line'],sort=False,observed=True).size().rename('cnt').reset_index()
 med=Q.groupby(k,sort=False,observed=True).line.median().rename('med').reset_index()
 cnt=cnt.merge(med,on=k,how='left')
 cnt['dist']=(cnt.line-cnt['med']).abs()
 cnt=cnt.sort_values(k+['cnt','dist','line'],ascending=[True,True,True,False,True,True],kind='stable')
 chosen=cnt.drop_duplicates(k)[k+['line']]
 Z=Q.merge(chosen,on=k+['line'],how='inner')
 out=[]
 # Vectorized medians followed by nearest actual quote selection.
 m=Z.groupby(k,sort=False,observed=True).agg(m1=('p1','median'),m2=('p2','median'),median_fair=('fair','median')).reset_index()
 Z=Z.merge(m,on=k,how='left')
 Z['d1']=(Z.p1-Z.m1).abs();Z['d2']=(Z.p2-Z.m2).abs()
 a=Z.sort_values(k+['d1','bookmaker'],kind='stable').drop_duplicates(k)
 b=Z.sort_values(k+['d2','bookmaker'],kind='stable').drop_duplicates(k)[k+['p2','bookmaker']].rename(columns={'p2':'price2','bookmaker':'book2'})
 a=a.merge(b,on=k,how='left')
 a['p2']=a.price2;a['book1']=a.bookmaker
 a['fair']=a.median_fair
 nb=Q.groupby(k,sort=False,observed=True).bookmaker.nunique().rename('n_books').reset_index()
 a=a.merge(nb,on=k,how='left')
 return a[['sport','gid','game_key','game_date','market','line','p1','p2','fair','t','book1','book2','n_books','source']].reset_index(drop=True)

def sharp(Q):
 """Pinnacle when available; otherwise median of other recognized sharp books."""
 if not len(Q):return consensus(Q)
 k=['sport','gid','market']
 p=Q[Q.bookmaker=='pinnacle'].copy()
 other=Q[Q.bookmaker.isin(SHARP[1:])].copy()
 pk=set(zip(p.sport,p.gid,p.market))
 if len(other):
  other=other[[x not in pk for x in zip(other.sport,other.gid,other.market)]]
 a=consensus(p);b=consensus(other)
 a['sharp_type']='pinnacle';b['sharp_type']='other_sharp'
 return pd.concat([a,b],ignore_index=True)

def books(sp=None):
 Q=data('books.parquet')
 if sp is not None:Q=Q[Q.sport==sp]
 return Q.copy()

def events():
 return data('events.parquet')

def attach_close(O,C):
 c=C[['sport','gid','market','line','fair','t','p1','p2']].rename(columns={
  'line':'close_line','fair':'close_fair','t':'close_t','p1':'close_p1','p2':'close_p2'})
 Z=O.merge(c,on=['sport','gid','market'],how='left')
 # Closing observation must be later than opening when both are timestamped.
 bad=Z.close_t.notna()&Z.t.notna()&(Z.close_t<=Z.t)
 Z.loc[bad,['close_line','close_fair','close_t','close_p1','close_p2']]=np.nan
 return Z

def settle_frame(Z):
 """Z has one row per selected bet with first, line, price, open_fair, close_line, close_fair."""
 Z=Z.copy().reset_index(drop=True)
 if not len(Z):
  for c in ['profit','payout','result','clv','line_clv','close_ev','raw_line_move']:
   Z[c]=pd.Series(dtype=float)
  return Z
 hs=Z.hs.to_numpy(float);aw=Z.away_score.to_numpy(float)
 line=Z.line.to_numpy(float);mk=Z.market.to_numpy()
 v=np.where(mk=='Total',hs+aw-line,np.where(mk=='Spread',hs-aw+line,hs-aw))
 first=Z['first'].to_numpy(bool)
 v=np.where(first,v,-v)
 price=Z.price.to_numpy(float)
 result=np.where(np.abs(v)<1e-9,0,np.where(v>0,1,-1))
 payout=np.where(result==1,1/price,np.where(result==0,1.,0.))
 if 'kalshi_cost' in Z:
  cost=Z.kalshi_cost.to_numpy(float)
  payout=np.where(result==1,1/cost,np.where(result==0,1.,0.))
 Z['result']=result;Z['payout']=payout;Z['profit']=payout-1
 clv=np.full(len(Z),np.nan);lc=np.full(len(Z),np.nan);ce=np.full(len(Z),np.nan)
 raw=np.full(len(Z),np.nan)
 for (sp,m),ix in Z.groupby(['sport','market'],sort=False).indices.items():
  z=Z.iloc[ix]
  cf=shift(z.close_fair.to_numpy(float),sp,m,z.close_line.to_numpy(float),z.line.to_numpy(float))
  of=shift(z.open_fair.to_numpy(float),sp,m,z.open_line.to_numpy(float),z.line.to_numpy(float))
  f=z['first'].to_numpy(bool)
  cf=np.where(f,cf,1-cf);of=np.where(f,of,1-of)
  clv[ix]=cf-of
  cost=z.kalshi_cost.to_numpy(float) if 'kalshi_cost' in z else z.price.to_numpy(float)
  ce[ix]=cf/cost-1
  diff=z.close_line.to_numpy(float)-z.open_line.to_numpy(float)
  raw[ix]=diff
  if m=='Total':lc[ix]=np.where(f,diff,-diff)
  elif m=='Spread':lc[ix]=np.where(f,-diff,diff)
 Z['clv']=clv;Z['line_clv']=lc;Z['close_ev']=ce;Z['raw_line_move']=raw
 ok=np.isfinite(hs)&np.isfinite(aw)&np.isfinite(price)&(price>0)
 return Z.loc[ok].reset_index(drop=True)

def add_games(Z):
 E=events()[['sport','gid','hs','away_score','home','away']].drop_duplicates(['sport','gid'])
 return Z.merge(E,on=['sport','gid'],how='inner')

def market_base(sp,mk=None):
 Q=books(sp)
 if mk is not None:Q=Q[Q.market==mk]
 O=Q[Q.phase=='open'];C=Q[Q.phase=='close']
 return Q,O,C
EARLIEST=False
_market_base=market_base
def market_base(sp,mk=None):
 Q,O,C=_market_base(sp,mk)
 if EARLIEST and sp=='NFL':O=Q[Q.phase=='open_earliest']
 return Q,O,C


def logit(p):
 p=np.clip(np.asarray(p,float),1e-5,1-1e-5)
 return np.log(p/(1-p))

def fit(train,test,features,lam=.03):
 X=train[features].apply(pd.to_numeric,errors='coerce').to_numpy(float,copy=True)
 T=test[features].apply(pd.to_numeric,errors='coerce').to_numpy(float,copy=True)
 X[~np.isfinite(X)]=np.nan;T[~np.isfinite(T)]=np.nan
 med=np.zeros(len(features))
 for j in range(len(features)):
  v=X[:,j][np.isfinite(X[:,j])]
  if len(v):med[j]=np.median(v)
 X=np.where(np.isfinite(X),X,med);T=np.where(np.isfinite(T),T,med)
 mu=X.mean(0);sd=X.std(0);sd[sd<1e-8]=1
 X=np.clip((X-mu)/sd,-5,5);T=np.clip((T-mu)/sd,-5,5)
 off=logit(train.fair);offt=logit(test.fair)
 y=train.hit.to_numpy(float)
 keep=np.abs(train.pay.to_numpy(float)-y)<1e-6
 A=np.column_stack([np.ones(len(X)),X]);B=np.column_stack([np.ones(len(T)),T])
 A=A[keep];yy=y[keep];oo=off[keep]
 def fun(w):
  z=oo+A@w
  loss=np.mean(np.logaddexp(0,z)-yy*z)+lam*np.sum(w*w)/2
  pr=1/(1+np.exp(-np.clip(z,-40,40)))
  return loss,A.T@(pr-yy)/len(yy)+lam*w
 res=optimize.minimize(fun,np.zeros(A.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':150})
 p=1/(1+np.exp(-np.clip(offt+B@res.x,-40,40)))
 return p,dict(zip(['intercept']+list(features),map(float,res.x)))

def model_bets(P,offers,sp,mk,th,mode='best'):
 """Select at most one bet per game using only opening prices and model predictions."""
 if not len(P) or not len(offers):return pd.DataFrame()
 base=P.copy()
 rows=[]
 # Build two-sided candidate offers.
 o=offers.copy()
 if mode=='consensus':
  o=o.copy()
 meta=base[['sport','gid','line','fair','pred','close_line','close_fair','close_t','t']].rename(
  columns={'line':'open_line','fair':'open_fair','t':'open_t'})
 o=o.drop(columns=[c for c in ['close_line','close_fair','close_t'] if c in o])
 o=o.merge(meta,on=['sport','gid'],how='inner')
 pp=shift(o.pred.to_numpy(float),sp,mk,o.open_line.to_numpy(float),o.line.to_numpy(float))
 sides=[]
 for first in [True,False]:
  z=o.copy()
  z['first']=first
  z['price']=z.p1 if first else z.p2
  z['model_p']=pp if first else 1-pp
  if 'book1' in z:z['book']=z.book1 if first else z.book2
  else:z['book']=z.bookmaker
  z['edge']=z.model_p-z.price
  sides.append(z)
 Z=pd.concat(sides,ignore_index=True)
 Z=Z[np.isfinite(Z.edge)&(Z.edge>th)]
 Z=Z.sort_values(['gid','edge','book'],ascending=[True,False,True],kind='stable').drop_duplicates(['sport','gid'])
 Z=add_games(Z)
 return settle_frame(Z)

NFL_TOTAL=['indoor','division','rest_diff','short_rest','pace','abs_spread','total_level','prior_total','prior_ou','turf']
NFL_SPREAD=['indoor','division','rest_diff','short_rest','pace','abs_spread','home_spread_line','total_level','prior_margin','prior_margin_vs_line','prior_ats','home_field']

def nfl_predictions(mk,earliest=False):
 G=data('nfl_train.parquet').copy().sort_values(['game_date','gid']).reset_index(drop=True)
 G=G[np.isfinite(G.hs)&np.isfinite(G.away_score)&np.isfinite(G.sp)&np.isfinite(G.tl)].copy()
 features=NFL_TOTAL if mk=='Total' else NFL_SPREAD
 assert not set(features)&{'temp','wind','wind_high','cold','weather_missing','qb_home_backup','qb_away_backup'}

 # Training set reproduces AFL-13's standard no-observed-weather specification.
 T=G.copy()
 T['line']=T.tl if mk=='Total' else -T.sp
 T['price']=110/210;T['fair']=.5
 v=T.hs+T.away_score-T.line if mk=='Total' else T.hs-T.away_score+T.line
 T['hit']=(v>0).astype(float);T['pay']=np.where(np.abs(v)<1e-9,T.price,T.hit)
 T['total_level']=T.tl;T['abs_spread']=T.sp.abs();T['home_spread_line']=-T.sp
 T['prior_margin_vs_line']=T.prior_margin+T.home_spread_line

 Q,O,C=market_base('NFL',mk)
 P=attach_close(consensus(O),consensus(C))
 P=P[P.source!='espn_recorded_untimestamped'].copy()
 P=P[P.game_date>='2020-08-01'].copy()
 other='Spread' if mk=='Total' else 'Total'
 _,O2,_=market_base('NFL',other)
 oth=consensus(O2)[['gid','line','t']].rename(columns={'line':'other_line','t':'other_t'})
 P=P.merge(oth,on='gid',how='left')
 # Only use the other market if it was available no later than this market's opening.
 P.loc[P.other_t>P.t,'other_line']=np.nan

 hist=collections.defaultdict(list)
 byday={d:g for d,g in G.groupby('game_date',sort=True)}
 days=sorted(byday)
 plays=data('nfl_plays.parquet')
 playmap={(str(r.gid),str(r.team)):float(r.plays) for r in plays.itertuples() if np.isfinite(r.plays)}
 gm=G.set_index('gid')
 P['season']=P.gid.map(gm.season)
 P=P[P.season.notna()].copy()
 P['cutoff']=[pd.Timestamp(t,unit='s',tz='UTC').tz_convert('America/New_York').strftime('%Y-%m-%d') for t in P.t]
 P['cutoff']=np.minimum(P.cutoff,P.game_date)

 # Build histories chronologically; each game's result becomes available only after its date.
 rows={}
 pacehist=collections.defaultdict(list)
 di=0
 changed=0
 for cutoff,block in P.sort_values('cutoff').groupby('cutoff',sort=True):
  while di<len(days) and days[di]<cutoff:
   for r in byday[days[di]].itertuples():
    m=r.hs-r.away_score
    hist[r.home].append((r.hs,r.away_score,m-r.sp,r.hs+r.away_score-r.tl,m))
    hist[r.away].append((r.away_score,r.hs,-(m-r.sp),r.hs+r.away_score-r.tl,-m))
    for team in [r.home,r.away]:
     pl=playmap.get((str(r.gid),str(team)))
     if pl is not None:pacehist[(int(r.season),team)].append(pl)
   di+=1
  def stat(team):
   z=hist[team][-16:]
   if not z:return np.full(5,np.nan)
   w=np.exp(-np.arange(len(z))[::-1]/8.)
   a=np.asarray(z,float);out=[]
   for j in range(5):
    ok=np.isfinite(a[:,j])
    out.append(float(np.average(a[ok,j],weights=w[ok])) if ok.any() else np.nan)
   return np.asarray(out)
  for i,r in block.iterrows():
   g=gm.loc[r.gid]
   H=stat(g.home);A=stat(g.away)
   x={c:g[c] for c in set(NFL_TOTAL+NFL_SPREAD+['prior_margin','prior_total']) if c in g.index}
   total=r.line if mk=='Total' else r.other_line
   spread=r.line if mk=='Spread' else r.other_line
   x.update(total_level=total,abs_spread=abs(spread) if np.isfinite(spread) else np.nan,home_spread_line=spread,
     prior_total=(H[0]+H[1]+A[0]+A[1])/2-total,
     prior_margin=H[4]-A[4],prior_ats=H[2]-A[2],prior_ou=(H[3]+A[3])/2)
   x['prior_margin_vs_line']=x['prior_margin']+spread
   hp=pacehist[(int(g.season),g.home)];ap=pacehist[(int(g.season),g.away)]
   if hp or ap:
    x['pace']=float(np.mean(hp)+np.mean(ap)) if len(hp)>=3 and len(ap)>=3 else np.nan
   else:
    x['pace']=np.nan
   if np.isfinite(g.prior_margin) and np.isfinite(x['prior_margin']) and abs(g.prior_margin-x['prior_margin'])>1e-8:changed+=1
   rows[i]=x
 X=pd.DataFrame.from_dict(rows,orient='index')
 for c in X:P[c]=X[c]
 P=P.sort_values(['game_date','gid']).reset_index(drop=True)
 pred=np.full(len(P),np.nan);coefs={};seen=set()
 for season in range(2020,2027):
  te=(P.season==season).to_numpy()
  if not te.any():continue
  test=P.loc[te]
  # Training outcomes must precede the earliest opening timestamp in the test season.
  cutoff=min(str(test.game_date.min()),str(test.cutoff.min()))
  train=T[(T.season<season)&(T.game_date<cutoff)]
  tg=set(train.gid);eg=set(test.gid)
  assert not(tg&eg) and not(seen&eg)
  assert train.game_date.max()<test.game_date.min()
  seen|=eg
  p,c=fit(train,test,features,lam=.03)
  pred[te]=p;coefs[str(season)]=c
  FOLDS.append(dict(track='T1',family=f'NFL|{mk}',fold=str(season),train_max=str(train.game_date.max()),
    test_min=str(test.game_date.min()),test_max=str(test.game_date.max()),train_games=len(tg),test_games=len(eg),game_overlap=0))
 P['pred']=pred
 P=P[np.isfinite(P.pred)].reset_index(drop=True)
 return P,O,dict(features=features,coefficients=coefs,prior_features_changed_to_preopen=changed)

def track1(s):
 plan={
 0:('Total','best'),1:('Total','consensus'),2:('Total','pinnacle'),3:('Total','soft'),
 4:('Spread','best'),5:('Spread','consensus'),6:('Spread','pinnacle'),7:('Spread','soft'),
 8:('Total','sharp'),9:('Spread','sharp'),10:('Total','direction'),11:('Spread','direction')}
 mk,mode=plan[s]
 P,O,meta=nfl_predictions(mk)
 fam=f'NFL|{mk}|{mode}'
 if mode in ['best','direction']:offers=O
 elif mode=='consensus':offers=consensus(O)
 elif mode=='pinnacle':offers=O[O.bookmaker=='pinnacle']
 elif mode=='soft':offers=consensus(O[O.bookmaker.isin(SOFT)])
 elif mode=='sharp':offers=sharp(O)

 if mode=='direction':
  # Every game: follow the model's direction relative to opening fair probability.
  Z=[]
  base=consensus(O).merge(P[['gid','pred','close_line','close_fair','close_t']],on='gid',how='inner')
  base['open_line']=base.line;base['open_fair']=base.fair
  base['first']=base.pred>=base.fair
  base['price']=np.where(base['first'],base.p1,base.p2)
  base['book']=np.where(base['first'],base.book1,base.book2)
  Z=settle_frame(add_games(base))
  for per,mask in periods(Z):
   record(Z[mask],'T1',fam,'all_directions|'+per,'NFL',mk,primary=per=='2022-2026')
  # Brier comparison against opening and closing fair probabilities.
  A=add_games(P.copy())
  v=A.hs+A.away_score-A.line if mk=='Total' else A.hs-A.away_score+A.line
  A=A[np.abs(v)>1e-9].copy();v=v.loc[A.index]
  y=(v>0).astype(float)
  A['brier_open']=(y-A.fair)**2-(y-A.pred)**2
  cf=shift(A.close_fair.to_numpy(float),'NFL',mk,A.close_line.to_numpy(float),A.line.to_numpy(float))
  A['brier_close']=(y-cf)**2-(y-A.pred)**2
  for per,mask in periods(A):
   diagnostic(A[mask],'T1',fam,'brier_improvement_vs_open|'+per,'NFL',mk,'brier_open')
   diagnostic(A[mask],'T1',fam,'brier_improvement_vs_close|'+per,'NFL',mk,'brier_close')
 else:
  for th in [.02,.04,.06]:
   Z=model_bets(P,offers,'NFL',mk,th)
   if not len(Z):
    for per in ['2020-2026','2022-2026']+[str(y) for y in range(2020,2027)]:
     record(pd.DataFrame(),'T1',fam,f'edge>{th:.2f}|{per}','NFL',mk,primary=per=='2022-2026')
    continue
   for per,mask in periods(Z):
    record(Z[mask],'T1',fam,f'edge>{th:.02f}|{per}','NFL',mk,primary=per=='2022-2026')
   if th==.02:
    Z.to_parquet(OUT/f'bets_t1_{mk.lower()}_{mode}.parquet',index=False,compression='zstd')
 if mode in ['best','consensus']:
  global EARLIEST
  saved_folds=len(FOLDS)
  EARLIEST=True
  try:PE,OE,_=nfl_predictions(mk,True)
  finally:EARLIEST=False
  del FOLDS[saved_folds:]
  offers_e=OE if mode=='best' else consensus(OE)
  for th in [.02,.04,.06]:
   ZE=model_bets(PE,offers_e,'NFL',mk,th)
   for per,mask in periods(ZE):
    if per in ['2020-2026','2022-2026']:
     record(ZE[mask],'T1',f'NFL|{mk}|{mode}|earliest_lookahead',f'edge>{th:.2f}|{per}','NFL',mk)
 cov=[]
 for season,g in P.groupby('season'):
  cov.append(dict(season=int(season),games=int(g.gid.nunique()),with_close=int(g.close_fair.notna().sum()),
    median_open_lead_hours=float(np.nanmedian((g.game_date.map(lambda x:0)+0))) if False else None))
 E=events();E=E[E.sport=='NFL'][['gid','start']]
 PP=P.merge(E,on='gid',how='left')
 cov=[]
 for season,g in PP.groupby('season'):
  cov.append(dict(season=int(season),games=int(g.gid.nunique()),with_close=int(g.close_fair.notna().sum()),
   median_open_lead_hours=float(np.nanmedian((g.start-g.t)/3600))))
 meta['coverage']=cov
 return meta

def periods(Z):
 if not len(Z):return []
 if 'season' not in Z:Z['season']=season_of('NFL',Z.game_date)
 out=[('2020-2026',np.ones(len(Z),bool)),('2022-2026',(Z.season>=2022).to_numpy())]
 for y in range(2020,2027):out.append((str(y),(Z.season==y).to_numpy()))
 return out

def folds_for(D,sp):
 """Chronological expanding folds. Prefer seasons, otherwise date blocks."""
 D=D.sort_values(['game_date','gid'])
 dates=sorted(D.game_date.unique())
 if len(dates)<3:return []
 seasons=sorted(set(D.season.astype(int)))
 counts=D.groupby('season').gid.nunique()
 usable=[s for s in seasons if counts.get(s,0)>=30]
 if len(usable)>=3:
  out=[]
  for j,s in enumerate(usable[1:],1):
   a=str(D.loc[D.season==s,'game_date'].min())
   b=str(D.loc[D.season==usable[j+1],'game_date'].min()) if j+1<len(usable) else '2026-12-27'
   out.append((a,b))
  return out
 cuts=[str(dates[int(len(dates)*q)]) for q in [.35,.50,.65,.80]]
 cuts=list(dict.fromkeys(cuts))
 return [(a,cuts[i+1] if i+1<len(cuts) else '2026-12-27') for i,a in enumerate(cuts)]

def mlb_supplement():
 """MLB has no timestamped opening archive; use recorded multi-book prices only as a labeled diagnostic."""
 return data('mlb_supplement.parquet').copy()

def track2(s):
 plan={12:('NBA',['Total']),13:('NBA',['Spread','ML']),14:('NHL',['Total']),15:('NHL',['Spread','ML']),
 16:('NCAAF',['Total','Spread','ML']),17:('NCAAB',['Total']),18:('NCAAB',['Spread','ML']),
 19:('MLB',['Total']),20:('NBA',['Total','Spread']),21:('NHL',['Total','Spread'])}
 sp,markets=plan[s]
 result=[]
 if sp=='MLB':
  return track2_mlb()
 for mk in markets:
  Q,O,C=market_base(sp,mk)
  if not len(O):
   result.append(dict(sport=sp,market=mk,skipped='no opening data'));continue
  P=attach_close(consensus(O),consensus(C))
  F=data('features.parquet');F=F[F.sport==sp].drop(columns=['game_key','game_date'])
  P=P.merge(F,on=['sport','gid'],how='left')
  P=add_games(P)
  other='Spread' if mk=='Total' else 'Total'
  _,O2,_=market_base(sp,other)
  ot=consensus(O2)[['gid','line','t']].rename(columns={'line':'other_line','t':'other_t'})
  P=P.merge(ot,on='gid',how='left')
  P.loc[P.other_t>P.t,'other_line']=np.nan
  P['season']=season_of(sp,P.game_date)
  sm,st=SIG[sp]['Spread'],SIG[sp]['Total']
  P['f_open_line']=P.line/sigma(sp,mk)
  P['f_open_total']=(P.line if mk=='Total' else P.other_line if mk=='Spread' else np.nan)/st
  P['f_open_spread']=(P.line if mk=='Spread' else P.other_line if mk=='Total' else np.nan)/sm
  P['f_prior_total_vs_line']=(P.f_prior_total-(P.line if mk=='Total' else P.other_line))/st
  P['f_prior_margin_vs_line']=P.f_prior_margin+(P.line if mk=='Spread' else P.other_line if mk=='Total' else 0)/sm
  P['f_books']=np.log1p(P.n_books)
  v=np.where(mk=='Total',P.hs+P.away_score-P.line,np.where(mk=='Spread',P.hs-P.away_score+P.line,P.hs-P.away_score))
  P['hit']=(v>0).astype(float);P['pay']=np.where(np.abs(v)<1e-9,P.p1,P.hit)
  P=P.sort_values(['game_date','gid']).reset_index(drop=True)
  features=['f_rest_diff','f_home_b2b','f_away_b2b','f_home','f_travel','f_tz','f_prior_total_vs_line',
    'f_prior_margin_vs_line','f_prior_offense','f_prior_defense','f_home_away_form','f_open_line','f_open_total','f_open_spread','f_books']
  target_clv=s in [20,21]
  pred=np.full(len(P),np.nan);seen=set()
  for fi,(a,b) in enumerate(folds_for(P,sp)):
   testmask=((P.game_date>=a)&(P.game_date<b)).to_numpy()
   if not testmask.any():continue
   test=P.loc[testmask]
   # Exclude training games whose outcomes were not yet known at the first test opening.
   starts=pd.to_numeric(test.t,errors='coerce')
   cutoff=a
   if starts.notna().any():
    cutoff=min(a,pd.Timestamp(starts.min(),unit='s',tz='UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d'))
   train=P[P.game_date<cutoff].copy()
   if len(train)<60:continue
   tg=set(train.gid);eg=set(test.gid)
   assert not(tg&eg) and not(seen&eg)
   assert train.game_date.max()<test.game_date.min()
   seen|=eg
   if target_clv:
    # Fit a ridge model to historical opening-to-closing movement, using only earlier games.
    tr=train[train.close_fair.notna()].copy()
    if len(tr)<60:continue
    cf=shift(tr.close_fair.to_numpy(float),sp,mk,tr.close_line.to_numpy(float),tr.line.to_numpy(float))
    from sklearn.linear_model import Ridge
    X=tr[features].to_numpy(float);T=test[features].to_numpy(float)
    med=np.array([np.nanmedian(X[:,j]) if np.isfinite(X[:,j]).any() else 0. for j in range(X.shape[1])])
    X=np.where(np.isfinite(X),X,med);T=np.where(np.isfinite(T),T,med)
    mu=X.mean(0);sd=X.std(0);sd[sd<1e-8]=1
    model=Ridge(alpha=100.)
    model.fit(np.clip((X-mu)/sd,-5,5),cf-tr.fair.to_numpy(float))
    p=np.clip(test.fair.to_numpy(float)+model.predict(np.clip((T-mu)/sd,-5,5)),.001,.999)
   else:
    p,_=fit(train,test,features,lam=.03)
   pred[testmask]=p
   FOLDS.append(dict(track='T2',family=f'{sp}|{mk}|'+('clv_model' if target_clv else 'outcome_model'),
    fold=str(fi),train_max=str(train.game_date.max()),test_min=str(test.game_date.min()),
    test_max=str(test.game_date.max()),train_games=len(tg),test_games=len(eg),game_overlap=0))
  P['pred']=pred
  P=P[np.isfinite(P.pred)].reset_index(drop=True)
  modelname='clv_model' if target_clv else 'outcome_model'
  fam=f'{sp}|{mk}|{modelname}'
  if not len(P):
   result.append(dict(sport=sp,market=mk,skipped='insufficient walk-forward data'));continue
  thresholds=[.005,.01,.02] if target_clv else [.02,.04,.06]
  for mode in ['best','consensus']:
   offers=O if mode=='best' else consensus(O)
   for th in thresholds:
    Z=model_bets(P,offers,sp,mk,th)
    record(Z,'T2',fam+f'|{mode}',f'edge>{th:.3f}',sp,mk,primary=True)
  # Fixed baselines: always first side and always second side at consensus.
  if not target_clv:
   for first,label in [(True,'always_over' if mk=='Total' else 'always_home'),(False,'always_under' if mk=='Total' else 'always_away')]:
    z=P.drop(columns=['hs','away_score','home','away']).copy()
    z['open_line']=z.line;z['open_fair']=z.fair;z['first']=first
    z['price']=z.p1 if first else z.p2
    record(settle_frame(add_games(z)),'T2',fam+'|baseline',label,sp,mk,kind='baseline')
  A=P[np.abs(np.where(mk=='Total',P.hs+P.away_score-P.line,np.where(mk=='Spread',P.hs-P.away_score+P.line,P.hs-P.away_score)))>1e-9].copy()
  A['brier_open']=(A.hit-A.fair)**2-(A.hit-A.pred)**2
  cf=shift(A.close_fair.to_numpy(float),sp,mk,A.close_line.to_numpy(float),A.line.to_numpy(float))
  A['brier_close']=(A.hit-cf)**2-(A.hit-A.pred)**2
  diagnostic(A,'T2',fam,'brier_improvement_vs_open',sp,mk,'brier_open')
  diagnostic(A,'T2',fam,'brier_improvement_vs_close',sp,mk,'brier_close')
  result.append(dict(sport=sp,market=mk,model=modelname,oos_games=int(P.gid.nunique()),
    with_close=int(P.close_fair.notna().sum()),features=features,
    supplemental_untimestamped=int((P.source=='espn_recorded_untimestamped').sum())))
 return dict(models=result)

def track2_mlb():
 M=mlb_supplement()
 if not len(M):return dict(models=[],skipped='No MLB data')
 # This archive does not identify opening versus closing quotes. Keep it diagnostic.
 M=M.sort_values(['game_date','gid']).reset_index(drop=True)
 M['season']=season_of('MLB',M.game_date)
 features=['f_rest_diff','f_home_b2b','f_away_b2b','f_travel','f_tz','f_prior_total_vs_line','f_prior_margin','f_open_line']
 pred=np.full(len(M),np.nan);seen=set()
 for fi,(a,b) in enumerate(folds_for(M,'MLB')):
  te=((M.game_date>=a)&(M.game_date<b)).to_numpy()
  train=M[M.game_date<a];test=M.loc[te]
  if len(train)<60 or not len(test):continue
  assert not(set(train.gid)&set(test.gid)) and not(seen&set(test.gid))
  seen|=set(test.gid)
  pred[te],_=fit(train,test,features,lam=.03)
  FOLDS.append(dict(track='T2',family='MLB|Total|untimestamped',fold=str(fi),train_max=str(train.game_date.max()),
   test_min=str(test.game_date.min()),test_max=str(test.game_date.max()),train_games=int(train.gid.nunique()),
   test_games=int(test.gid.nunique()),game_overlap=0))
 M['pred']=pred;M=M[np.isfinite(M.pred)].copy()
 M['open_line']=M.line;M['open_fair']=M.fair;M['close_line']=np.nan;M['close_fair']=np.nan
 for th in [.02,.04,.06]:
  z=M.copy()
  e1=z.pred-z.p1;e2=(1-z.pred)-z.p2
  z['first']=e1>=e2;z['price']=np.where(z['first'],z.p1,z.p2)
  z=z[np.maximum(e1,e2)>th]
  record(settle_frame(z),'T2','MLB|Total|untimestamped_archive',f'edge>{th:.3f}','MLB','Total',
    kind='diagnostic_untimestamped',extra=dict(forward=False))
 return dict(models=[dict(sport='MLB',market='Total',oos_games=int(M.gid.nunique()),with_close=0,
   note='No timestamped MLB opening snapshots were present. Recorded multi-book MLB prices are diagnostic only; opening-to-closing CLV is unavailable.')])

def cross_candidates(sp,mk,reference='sharp'):
 Q,O,C=market_base(sp,mk)
 U=Q[Q.phase=='open_multi'].copy()
 if not len(U):return pd.DataFrame(),{}
 if reference=='pinnacle':
  R=consensus(U[U.bookmaker=='pinnacle'])
 elif reference=='bovada':
  R=consensus(U[U.bookmaker=='bovada'])
 else:
  R=sharp(U)
 if not len(R):return pd.DataFrame(),{}
 S=U[U.bookmaker.isin(SOFT)].copy()
 R=R[['sport','gid','line','fair','t','book1']].rename(columns={'line':'ref_line','fair':'ref_fair','t':'ref_t','book1':'ref_book'})
 S=S.merge(R,on=['sport','gid'],how='inner')
 assert (S.t==S.ref_t).all()
 S=attach_close(S,consensus(C))
 if not len(S):return pd.DataFrame(),{}
 rp=shift(S.ref_fair.to_numpy(float),sp,mk,S.ref_line.to_numpy(float),S.line.to_numpy(float))
 sides=[]
 for first in [True,False]:
  z=S.copy();z['first']=first
  z['price']=z.p1 if first else z.p2
  z['book']=z.bookmaker
  z['sharp_p']=rp if first else 1-rp
  z['edge']=z.sharp_p-z.price
  if mk=='Total':lag=z.ref_line-z.line
  elif mk=='Spread':lag=z.line-z.ref_line
  else:lag=np.zeros(len(z))
  z['line_lag']=lag if first else -lag
  z['open_line']=z.line
  z['open_fair']=z.fair
  sides.append(z)
 Z=pd.concat(sides,ignore_index=True)
 Z=settle_frame(add_games(Z))
 Z['season']=season_of(sp,Z.game_date)
 disp=U.groupby(['sport','gid']).agg(line_min=('line','min'),line_max=('line','max'),books=('bookmaker','nunique'))
 same=U.merge(R[['sport','gid','ref_line']],on=['sport','gid'])
 same=same[np.isclose(pd.to_numeric(same.line,errors='coerce').to_numpy(float),pd.to_numeric(same.ref_line,errors='coerce').to_numpy(float))]
 fd=same.groupby(['sport','gid']).fair.agg(['min','max'])
 desc=dict(sport=sp,market=mk,reference=reference,multi_book_games=int(U.gid.nunique()),
   sharp_games=int(R.gid.nunique()),pinnacle_games=int(U.loc[U.bookmaker=='pinnacle','gid'].nunique()),
   mean_line_range=float((disp.line_max-disp.line_min).mean()) if len(disp) else None,
   mean_same_line_fair_range_pp=float(100*(fd['max']-fd['min']).mean()) if len(fd) else None,
   mean_sharp_minus_soft_implied_pp=float(100*Z.edge.mean()) if len(Z) else None)
 return Z,desc

def pick(Z,rule,th):
 if not len(Z):return Z.copy()
 col='edge' if rule=='price' else 'line_lag'
 z=Z[Z[col]>=th-1e-12].copy()
 z=z.sort_values(['sport','gid','edge','book'],ascending=[True,True,False,True],kind='stable')
 return z.drop_duplicates(['sport','gid','market']).reset_index(drop=True)

def walk_select(Z,rules):
 """Choose a rule using only earlier dates; evaluate on subsequent chronological blocks."""
 if not len(Z):return pd.DataFrame(),[]
 D=Z[['game_date','gid','season']].drop_duplicates('gid').copy()
 out=[];choices=[];seen=set()
 for a,b in folds_for(D,Z.sport.iloc[0]):
  train=Z[Z.game_date<a];test=Z[(Z.game_date>=a)&(Z.game_date<b)]
  best=None
  for rule,th in rules:
   z=pick(train,rule,th)
   if z.gid.nunique()<30:continue
   score=float(z.profit.mean())
   if z.clv.notna().sum()>=30:score+=float(z.close_ev.mean())
   if best is None or score>best[0]:best=(score,rule,th)
  if best is None:continue
  z=pick(test,best[1],best[2])
  assert not(set(train.gid)&set(test.gid))
  assert not(seen&set(z.gid))
  seen|=set(z.gid)
  out.append(z)
  choices.append(dict(start=a,end=b,rule=best[1],threshold=best[2],train_score=best[0]))
  if len(train) and len(test):
   FOLDS.append(dict(track='T3',family=f'{Z.sport.iloc[0]}|{Z.market.iloc[0]}',fold=a,
    train_max=str(train.game_date.max()),test_min=str(test.game_date.min()),test_max=str(test.game_date.max()),
    train_games=int(train.gid.nunique()),test_games=int(test.gid.nunique()),game_overlap=0))
 return (pd.concat(out,ignore_index=True) if out else pd.DataFrame()),choices

def track3(s):
 plan={22:['NFL'],23:['NBA'],24:['NHL'],25:['NCAAF'],26:['NCAAB'],27:['MLB'],
       28:['NFL','NBA','NHL','NCAAF','MLB'],29:['NFL','NBA','NHL','NCAAF','NCAAB','MLB']}
 sports=plan[s]
 desc=[];selected={}
 if s<28:
  for sp in sports:
   for mk in ['Total','Spread','ML']:
    for ref in ['sharp','pinnacle']:
     Z,d=cross_candidates(sp,mk,ref)
     if d:desc.append(d)
     rules=[('price',.02),('price',.03),('price',.04)]
     if mk!='ML':rules += [('line',1.),('line',1.5)]
     fam=f'{sp}|{mk}|{ref}_vs_soft'
     for rule,th in rules:
      z=pick(Z,rule,th) if len(Z) else pd.DataFrame()
      record(z,'T3',fam,f'{rule}>={th:.2f}',sp,mk,primary=ref=='sharp')
     if len(Z):
      w,ch=walk_select(Z,rules)
      record(w,'T3',fam,'walk_forward_selected',sp,mk,primary=ref=='sharp')
      selected[fam]=ch
  return dict(dispersion=desc,walk_forward=selected)
 pool=collections.defaultdict(list)
 for sp in sports:
  for mk in ['Total','Spread','ML']:
   Z,d=cross_candidates(sp,mk,'sharp' if s==28 else 'bovada')
   if not len(Z):continue
   if s==28:
    rules=[('price',.02),('price',.03),('price',.04)]+([] if mk=='ML' else [('line',1.),('line',1.5)])
    for rule,th in rules:
     pool[(mk,rule,th)].append(pick(Z,rule,th))
   else:
    for th in [.02,.03,.04]:
     record(pick(Z,'price',th),'T3',f'{sp}|{mk}|bovada_vs_soft',f'price>={th:.2f}',sp,mk)
 if s==28:
  for (mk,rule,th),parts in pool.items():
   z=pd.concat(parts,ignore_index=True)
   record(z,'T3',f'CORE5|{mk}|sharp_vs_soft',f'{rule}>={th:.2f}','CORE5',mk,primary=True)
 else:
  for sp in sports:
   for mk in ['Total','Spread']:
    Z,_=cross_candidates(sp,mk,'sharp')
    if not len(Z):continue
    for bk in ['draftkings','fanduel','betmgm','williamhill_us','fanatics']:
     z=pick(Z[Z.book==bk],'price',.02)
     record(z,'T3',f'{sp}|{mk}|sharp_vs_{bk}','price>=0.02',sp,mk)
 return dict(pooled=True)

def kalshi_frame(sp,reference):
 K=data('kalshi.parquet');K=K[K.sport==sp].copy()
 if not len(K):return pd.DataFrame()
 Q=books(sp)
 O=Q[(Q.phase=='open')&(Q.source!='espn_recorded_untimestamped')]
 C=Q[(Q.phase=='close')&(Q.source!='espn_recorded_untimestamped')]
 R=sharp(O) if reference=='sharp' else consensus(O)
 if reference=='sharp':
  U=Q[(Q.phase=='open_multi')&(Q.source!='espn_recorded_untimestamped')]
  RU=sharp(U)
  if len(RU):
   have=set(zip(R.sport,R.gid,R.market))
   RU=RU[[x not in have for x in zip(RU.sport,RU.gid,RU.market)]]
   R=pd.concat([R,RU],ignore_index=True)
 if not len(R):return pd.DataFrame()
 R=R[['sport','gid','market','line','fair','t','n_books']].rename(columns={'line':'sb_line','fair':'sb_fair','t':'sb_t'})
 CC=consensus(C)[['sport','gid','market','line','fair','t']].rename(columns={'line':'close_line','fair':'close_fair','t':'close_t'})
 Z=K.merge(R,on=['sport','gid','market'],how='inner')
 Z=Z[(Z.sb_t<=Z.t)&(Z.t<Z.tipoff)&(Z.sb_t<Z.tipoff)].copy()
 if not len(Z):return Z
 Z=Z.merge(CC,on=['sport','gid','market'],how='left')
 Z.loc[Z.close_t.notna()&(Z.close_t<=Z.t),['close_line','close_fair','close_t']]=np.nan
 Z['sb_p']=np.nan;Z['close_p']=np.nan
 for mk,ix in Z.groupby('market').indices.items():
  z=Z.iloc[ix]
  p=shift(z.sb_fair.to_numpy(float),sp,mk,z.sb_line.to_numpy(float),z.line.to_numpy(float))
  c=shift(z.close_fair.to_numpy(float),sp,mk,z.close_line.to_numpy(float),z.line.to_numpy(float))
  f=z['first'].to_numpy(bool)
  Z.iloc[ix,Z.columns.get_loc('sb_p')]=np.where(f,p,1-p)
  Z.iloc[ix,Z.columns.get_loc('close_p')]=np.where(f,c,1-c)
 Z['price']=Z.ask.astype(float)
 Z['kalshi_cost']=Z.price+.07*Z.price*(1-Z.price)
 Z['edge']=Z.sb_p-Z.kalshi_cost
 Z['exact']=np.isclose(Z.line,Z.sb_line)
 Z['lead_hours']=(Z.tipoff-Z.t)/3600
 # Last observed Kalshi midpoint before canonical tipoff, for market-movement diagnostics.
 last=K.sort_values('t').drop_duplicates(['ticker','side'],keep='last')[['ticker','side','t','bid','ask']].rename(
   columns={'t':'last_t','bid':'last_bid','ask':'last_ask'})
 Z=Z.merge(last,on=['ticker','side'],how='left')
 Z['kalshi_mid_move']=np.where(Z.last_t>Z.t,(Z.last_bid+Z.last_ask)/2-(Z.bid+Z.ask)/2,np.nan)
 Z['result']=np.where(Z.hit==1,1,-1)
 Z['payout']=np.where(Z.hit==1,1/Z.kalshi_cost,0.)
 Z['profit']=Z.payout-1
 Z['clv']=Z.close_p-Z.sb_p
 Z['close_ev']=Z.close_p/Z.kalshi_cost-1
 diff=Z.close_line-Z.sb_line
 Z['line_clv']=np.where(Z.market=='Total',np.where(Z['first'],diff,-diff),
                np.where(Z.market=='Spread',np.where(Z['first'],-diff,diff),np.nan))
 assert (Z.sb_t<=Z.t).all() and (Z.t<Z.tipoff).all()
 return Z

def kalshi_pick(Z,th=None,baseline=False):
 if not len(Z):return Z.copy()
 z=Z if th is None else Z[Z.edge>=th-1e-12]
 z=z.copy()
 if baseline:
  z['_dist']=((z.bid+z.ask)/2-.5).abs()
  z=z.sort_values(['game_key','market','t','_dist','ticker','side'],kind='stable')
 else:
  z=z.sort_values(['game_key','market','t','edge','ticker','side'],ascending=[True,True,True,False,True,True],kind='stable')
 return z.drop_duplicates(['sport','game_key','market']).reset_index(drop=True)

def track4(s):
 plan={30:['NBA'],31:['NFL'],32:['NHL'],33:['NCAAF','MLB'],34:['NCAAB'],35:['NBA','NFL','NHL','NCAAF','MLB']}
 sports=plan[s];coverage=[]
 pooled=collections.defaultdict(list)
 for sp in sports:
  for ref in ['sharp','consensus']:
   Z=kalshi_frame(sp,ref)
   coverage.append(dict(sport=sp,reference=ref,rows=int(len(Z)),
     games=int(Z.game_key.nunique()) if len(Z) else 0,
     exact_rows=int(Z.exact.sum()) if len(Z) else 0,
     timing_violations=int(((Z.sb_t>Z.t)|(Z.t>=Z.tipoff)).sum()) if len(Z) else 0))
   for mk in ['Total','Spread','ML']:
    M=Z[Z.market==mk] if len(Z) else pd.DataFrame()
    subsets={'all_translated':M}
    if len(M):
     subsets['exact_line']=M[M.exact]
     subsets['liquid']=M[(M.ask-M.bid)<=.03]
     subsets['early_6h']=M[M.lead_hours>=6]
    else:
     for n in ['exact_line','liquid','early_6h']:subsets[n]=M
    for name,D in subsets.items():
     for th in [.02,.03]:
      z=kalshi_pick(D,th)
      if s==35:pooled[(mk,ref,name,th)].append(z)
      else:record(z,'T4',f'{sp}|{mk}|kalshi_vs_{ref}|{name}',f'net_edge>={th:.2f}',sp,mk,
                  primary=(ref=='sharp' and name in ['all_translated','exact_line']))
    if s!=35:
     b=kalshi_pick(M,baseline=True)
     record(b,'T4',f'{sp}|{mk}|kalshi_vs_{ref}|baseline','first_available_near_50',sp,mk,kind='baseline')
     if len(b):
      diagnostic(b,'T4',f'{sp}|{mk}|kalshi_vs_{ref}|baseline','kalshi_midpoint_movement',sp,mk,'kalshi_mid_move',100)
 if s==35:
  for (mk,ref,name,th),parts in pooled.items():
   parts=[p for p in parts if len(p)]
   z=pd.concat(parts,ignore_index=True) if parts else pd.DataFrame()
   record(z,'T4',f'CORE5|{mk}|kalshi_vs_{ref}|{name}',f'net_edge>={th:.2f}','CORE5',mk,primary=ref=='sharp')
 return dict(coverage=coverage)

def main():
 global SHARD
 ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=None);a=ap.parse_args()
 SHARD=a.shard if a.shard is not None else int(os.environ.get('AGENT37_SHARD_INDEX','0'))
 started=time.time()
 verification={}
 for p in sorted(IN.rglob('*')):
  if not p.is_file():continue
  low=p.name.lower()
  assert not any(x in low for x in ['.db','.sqlite','-wal','-shm','api_key']),p
  if p.suffix=='.parquet':
   import pyarrow.parquet as pq
   names=pq.ParquetFile(p).schema_arrow.names
   if 'game_date' in names:
    d=pd.read_parquet(p,columns=['game_date']).game_date.dropna().astype(str)
    bad=int((d>='2026-12-27').sum());assert bad==0,(p,bad)
    verification[p.name]=dict(rows=len(d),max_game_date=str(d.max()) if len(d) else None,rows_ge_cutoff=bad)
 if SHARD<12:res=track1(SHARD)
 elif SHARD<22:res=track2(SHARD)
 elif SHARD<30:res=track3(SHARD)
 else:res=track4(SHARD)
 keys=[(r['track'],r['family'],r['hypothesis']) for r in LEDGER]
 assert len(keys)==len(set(keys)), 'duplicate hypotheses'
 out=dict(version='AFL-14',shard=SHARD,seconds=time.time()-started,result=res,ledger=LEDGER,folds=FOLDS,verification=verification)
 with open(OUT/'result.json','w') as f:json.dump(clean(out),f,default=str)
 print('finished shard',SHARD,'tests',len(LEDGER),'seconds',round(time.time()-started,1),flush=True)

if __name__=='__main__':main()
