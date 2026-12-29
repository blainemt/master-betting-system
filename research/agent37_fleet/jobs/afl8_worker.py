#!/usr/bin/env python3
"""AFL-8 research/paper worker. Hard cutoff 2026-12-26."""
import sys, argparse, json, math, os, re, time, traceback, warnings
from pathlib import Path
import numpy as np
import pandas as pd
warnings.filterwarnings('ignore')
IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'))
OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'))
MAXD='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
def find(name):
 hits=sorted(IN.rglob(name))
 if not hits:raise FileNotFoundError(name)
 return hits[0]
# ================= AFL-7 common =================
from scipy import stats
from sklearn.isotonic import IsotonicRegression

EDGES=np.array([0,1.1,2,3,5,10,20,50,100,250,np.inf],float)
# Bins are left-closed. Index 0 is below 1.1x and is only a fallback.
FINE=[1.1,2,3,5,10,20,50,100,250]
FLAB=['1.1-2x','2-3x','3-5x','5-10x','10-20x','20-50x','50-100x','100-250x','250x+']
LEDGER=[]
SHARD=-1

def clean_json(o):
 if isinstance(o,dict):return {str(k):clean_json(v) for k,v in o.items()}
 if isinstance(o,(list,tuple)):return [clean_json(v) for v in o]
 if isinstance(o,np.ndarray):return clean_json(o.tolist())
 if isinstance(o,(np.integer,)):return int(o)
 if isinstance(o,(np.bool_,)):return bool(o)
 if isinstance(o,(float,np.floating)):
  return float(o) if np.isfinite(o) else None
 if o is pd.NA or o is pd.NaT:return None
 return o

def save(name,obj):
 with open(OUT/name,'w') as f:json.dump(clean_json(obj),f,indent=1,default=str)

def bin_idx(m):
 m=np.asarray(m,float)
 return np.clip(np.searchsorted(np.array(FINE),m,side='right')-1,0,8)

def pava_dec(y,w):
 vals=[];weights=[];counts=[]
 for yy,ww in zip(y,w):
  vals.append(float(yy));weights.append(float(ww));counts.append(1)
  while len(vals)>1 and vals[-2]<vals[-1]:
   w2=weights[-2]+weights[-1]
   v=(vals[-2]*weights[-2]+vals[-1]*weights[-1])/w2
   c=counts[-2]+counts[-1]
   vals[-2:]=[v];weights[-2:]=[w2];counts[-2:]=[c]
 return np.repeat(vals,counts)

class Curve:
 def __init__(self,d,weights=None):
  d=d.reset_index(drop=True)
  x=d.posted_mult.values.astype(float);y=d.ratio.values.astype(float)
  w=np.ones(len(d)) if weights is None else np.asarray(weights,float)
  ok=w>0
  x=x[ok];y=y[ok];w=w[ok]
  b=bin_idx(x)
  self.med=np.full(9,np.nan);self.mean=np.full(9,np.nan);self.n=np.zeros(9);self.center=np.full(9,np.nan)
  for i in range(9):
   z=b==i
   if z.any():
    order=np.argsort(y[z]);yy=y[z][order];ww=w[z][order]
    cw=np.cumsum(ww);half=cw[-1]/2
    j=np.searchsorted(cw,half,side='left')
    if abs(cw[j]-half)<1e-10 and j+1<len(yy):self.med[i]=(yy[j]+yy[j+1])/2
    else:self.med[i]=yy[j]
    self.mean[i]=np.average(y[z],weights=w[z]);self.n[i]=w[z].sum()
    self.center[i]=np.exp(np.average(np.log(x[z]),weights=w[z]))
  lx=np.log(x)
  X=np.column_stack([np.ones(len(x)),lx])
  sw=np.sqrt(w)
  self.lin=np.linalg.lstsq(X*sw[:,None],y*sw,rcond=None)[0]
  valid=np.isfinite(self.med)
  BX=np.column_stack([np.ones(valid.sum()),np.log(self.center[valid])])
  bw=np.sqrt(np.sqrt(self.n[valid]))
  self.log=np.linalg.lstsq(BX*bw[:,None],np.log(self.med[valid])*bw,rcond=None)[0]
  if self.log[1]>0:self.log=np.array([np.log(np.median(y)),0.])
  # Monotonic parametric fit: nonnegative slope is constrained to a flat curve.
  if self.lin[1]>0:self.lin=np.array([np.average(y,weights=w),0.])
  self.iso_x=self.center[np.isfinite(self.med)]
  self.iso_y=pava_dec(self.med[np.isfinite(self.med)],self.n[np.isfinite(self.med)])

 def __call__(self,m,model='empirical'):
  m=np.asarray(m,float)
  if model=='empirical':
   out=self.med[bin_idx(m)].copy()
   miss=~np.isfinite(out)
   if miss.any():out[miss]=np.interp(np.log(np.maximum(m[miss],1)),np.log(self.iso_x),self.iso_y)
   return out
  if model=='isotonic':return np.interp(np.log(np.maximum(m,1)),np.log(self.iso_x),self.iso_y)
  if model=='loglinear':return np.clip(self.lin[0]+self.lin[1]*np.log(np.maximum(m,1)),.01,1.5)
  if model=='loglog':return np.clip(np.exp(self.log[0]+self.log[1]*np.log(np.maximum(m,1))),.01,1.5)
  raise ValueError(model)

MODELS=['empirical','isotonic','loglinear','loglog']

def bootstrap_weights(d,B=5000,seed=37):
 dates,inv=np.unique(d.date.astype(str).values,return_inverse=True)
 rng=np.random.default_rng(seed)
 for _ in range(B):
  c=rng.multinomial(len(dates),np.ones(len(dates))/len(dates))
  yield c[inv]

def ci(a):
 a=np.asarray(a,float);a=a[np.isfinite(a)]
 if len(a)==0:return [None,None]
 return [float(np.quantile(a,.025)),float(np.quantile(a,.975))]

def test_values(effect,influence,clusters):
 inf=np.asarray(influence,float);c=pd.Series(np.asarray(clusters)).astype(str)
 ok=np.isfinite(inf)
 inf=inf[ok];c=c[ok]
 if len(inf)<3:return {'t':None,'p':None,'se':None,'clusters':int(c.nunique())}
 s=pd.Series(inf).groupby(c.values).sum().values
 G=len(s)
 if G<2:return {'t':None,'p':None,'se':None,'clusters':int(G)}
 se=float(np.sqrt((s*s).sum()*G/(G-1)))
 if se<=1e-12:return {'t':None,'p':None,'se':None,'clusters':int(G)}
 t=float(effect/se)
 return {'t':t,'p':float(2*stats.t.sf(abs(t),G-1)),'se':se,'clusters':int(G)}

def record(track,family,hyp,effect,inf,dates,games,level=None,kind='diagnostic',shadow=False,
           ex_top=None,ex_top3=None,primary=False,extra=None,unique_games=None):
 dates=np.asarray(dates).astype(str);games=np.asarray(games).astype(str)
 tg=test_values(effect,inf,games);td=test_values(effect,inf,dates)
 ps=[tg['p'],td['p']]
 p=max(ps) if all(v is not None for v in ps) else None
 ng=int(unique_games if unique_games is not None else len(set(games)))
 row=dict(version='AFL-8',track=track,shard=SHARD,family=family,hypothesis=hyp,kind=kind,
   effect=float(effect) if effect is not None else None,level_effect=level,
   t_game=tg['t'],t_date=td['t'],p_game=ps[0],p_date=ps[1],p_conservative=p,
   n=int(len(dates)),games=ng,dates=int(len(set(dates))),shadow=bool(shadow),primary=bool(primary),
   ev_ex_top_payout=ex_top,ev_ex_top3_payout=ex_top3)
 if extra:row.update(extra)
 LEDGER.append(row)
 return row

def mean_test(track,family,hyp,y,dates,games,**kw):
 y=np.asarray(y,float)
 if len(y)==0:return None
 m=float(y.mean())
 return record(track,family,hyp,m,(y-m)/len(y),dates,games,**kw)



CACHE={}
def data(name):
 if name not in CACHE:
  d=pd.read_parquet(find(name))
  for c in ['game_date','date','max_game_date','slate_date_ticket']:
   if c in d:
    v=d[c].dropna().astype(str)
    assert not (v>MAXD).any(),(name,c)
  CACHE[name]=d
 return CACHE[name]

def curves():
 if 'curves' in CACHE:return CACHE['curves']
 A=data('rfq_fills.parquet')
 dates=set(data('fullboard_legs.parquet').game_date)|set(data('selected_legs.parquet').game_date)
 out={}
 for d in sorted(dates):
  past=A[A.date<d]
  if len(past)>=10:
   assert str(past.date.max())<d
   out[d]=Curve(past)
 CACHE['curves']=out
 return out

def filtered(D):
 return D[(D.ask>=.85)&(~D.nba_prot_yes.astype(bool))&(~D.nba_pts_yes.astype(bool))].copy()

def pool(name):
 key='pool:'+name
 if key in CACHE:return CACHE[key]
 if name.startswith('selected'):D=data('selected_legs.parquet').copy()
 else:D=data('fullboard_legs.parquet').copy()
 assert set(D.price_type.dropna())=={'real_kalshi_ask'}
 D=D[D.sport.isin(CORE)&(D.timing!='in_game')].copy()
 if name!='selected_afl7_reproduction':
  D=D[D.sport!='NCAAB'].copy()
 if name=='fullboard_unselected':D=D[~D.on_real_ticket.astype(bool)].copy()
 if name.endswith('_confirmed'):D=D[D.timing=='pregame'].copy()
 if name=='fullboard_liquid':
  D=D[D.bid.notna()&((D.ask-D.bid)<=.0500001)].copy()
 if name=='fullboard_props':
  D=D[~D.family.isin(['ML','Spread','Total'])].copy()
 CACHE[key]=D
 return D

def build(D,K=3,minask=.80,mixed=False):
 rows=[]
 if D is None or len(D)==0:return pd.DataFrame()
 D=D[(D.ask>=minask)&(D.ask<1)]
 for date,S in D.groupby('game_date',sort=True):
  # Highest ask; deterministic lexical tie break.
  S=S.sort_values(['ask','leg_key'],ascending=[False,True],kind='stable')
  games=set();players=set();idx=[]
  def take(r,i):
   g=r.game_key
   p=r.player_key if isinstance(r.player_key,str) else None
   if g in games or (p is not None and p in players):return False
   games.add(g)
   if p is not None:players.add(p)
   idx.append(i);return True
  recs=list(S[['game_key','player_key','side']].itertuples(index=False))
  if mixed:
   for side in ['no','yes']:
    for i,r in enumerate(recs):
     if r.side==side and take(r,i):break
   if len(idx)<2:continue
  for i,r in enumerate(recs):
   if len(idx)>=K:break
   take(r,i)
  if len(idx)<K:continue
  P=S.iloc[idx]
  asks=P.ask.to_numpy(float)
  imp=float(np.prod(asks))
  gs=tuple(P.game_key.astype(str))
  assert len(set(gs))==K
  rows.append(dict(date=str(date),anchor=gs[0],games=gs,n_legs=K,won=bool(P.hit.sum()==K),
    indep=imp,mult=1/imp,asks=tuple(asks.tolist()),hits=tuple(int(x) for x in P.hit),
    leg_keys=tuple(P.leg_key.astype(str)),sports=','.join(sorted(set(P.sport))),
    families=','.join(f'{a} {b}' for a,b in zip(P.sport,P.family)),
    sides=','.join(P.side.astype(str)),
    overlap_legs=int(P.on_real_ticket.sum()) if 'on_real_ticket' in P else K))
 return pd.DataFrame(rows)

def priced(R):
 if R is None or len(R)==0:return pd.DataFrame()
 C=curves();rows=[]
 for j,r in R.iterrows():
  past=R[R.date<r.date]
  prior=10.
  base=float(past.indep.mean()) if len(past) else float(r.indep)
  ratio=(float(past.won.sum())+prior*base)/(float(past.indep.sum())+prior*base)
  if r.date not in C:continue
  c=C[r.date]
  rr=r.to_dict()
  rr['effective']=float(r.mult*c(np.array([r.mult]),'empirical')[0])
  rr['isotonic']=float(r.mult*c(np.array([r.mult]),'isotonic')[0])
  rr['p_est']=float(np.clip(r.indep*ratio,0,1))
  rr['pay']=float(rr['effective'])*float(r.won)
  rr['pay_iso']=float(rr['isotonic'])*float(r.won)
  rows.append(rr)
 return pd.DataFrame(rows)

def forward_start(name):
 D=pool(name)
 ds=sorted(D.game_date.unique())
 return ds[min(8,len(ds)-1)]

def excl(pay,k=1):
 pay=np.asarray(pay,float)
 if len(pay)<=k:return None
 idx=np.argsort(-pay,kind='stable')[:k]
 keep=np.ones(len(pay),bool);keep[idx]=False
 return float(pay[keep].mean()-1)

def boot(y,dates,B=5000,seed=71):
 y=np.asarray(y,float)
 if len(y)==0:return [None,None]
 df=pd.DataFrame({'y':y,'d':np.asarray(dates).astype(str)}).groupby('d').y.agg(['sum','count'])
 s=df['sum'].values;n=df['count'].values
 rng=np.random.default_rng(seed);out=[]
 for start in range(0,B,1000):
  z=min(1000,B-start)
  ix=rng.integers(0,len(s),size=(z,len(s)))
  out.extend((s[ix].sum(1)/n[ix].sum(1)).tolist())
 return ci(out)

def multi_game_test(effect,inf,games):
 # Distribute each ticket's influence equally across its constituent games.
 vals=[];labs=[]
 for v,gs in zip(inf,games):
  if isinstance(gs,(str,np.str_)):gs=(gs,)
  gs=list(gs)
  for g in gs:
   vals.append(float(v)/len(gs));labs.append(str(g))
 return test_values(effect,vals,labs)

def logtest(track,fam,hyp,y,dates,games,level=None,kind='diagnostic',shadow=False,
            ex_top=None,ex_top3=None,primary=False,forward=True,extra=None):
 y=np.asarray(y,float)
 dates=np.asarray(dates).astype(str)
 ok=np.isfinite(y)
 if not ok.all():
  y=y[ok];dates=dates[ok];games=[g for g,o in zip(games,ok) if o]
 if len(y)==0:
  row=dict(version='AFL-8',track=track,shard=SHARD,family=fam,hypothesis=hyp,kind=kind,
   effect=None,level_effect=level,t_game=None,t_date=None,p_game=None,p_date=None,p_conservative=None,
   n=0,games=0,dates=0,shadow=bool(shadow),primary=bool(primary),ev_ex_top_payout=None,ev_ex_top3_payout=None,
   forward=bool(forward))
  LEDGER.append(row);return row
 m=float(y.mean());inf=(y-m)/len(y)
 tg=multi_game_test(m,inf,games);td=test_values(m,inf,dates)
 ps=[tg['p'],td['p']]
 ug=set()
 for g in games:
  if isinstance(g,(str,np.str_)):ug.add(str(g))
  else:ug.update(map(str,g))
 row=dict(version='AFL-8',track=track,shard=SHARD,family=fam,hypothesis=hyp,kind=kind,
  effect=m,level_effect=level,t_game=tg['t'],t_date=td['t'],p_game=ps[0],p_date=ps[1],
  p_conservative=max(ps) if all(p is not None for p in ps) else None,
  n=int(len(y)),games=len(ug),dates=int(len(set(dates))),shadow=bool(shadow),primary=bool(primary),
  ev_ex_top_payout=ex_top,ev_ex_top3_payout=ex_top3,forward=bool(forward))
 if extra:row.update(extra)
 LEDGER.append(row)
 return row

def summarize(R,col='pay',bootstrap=True):
 if R is None or len(R)==0:return dict(tickets=0,dates=0,games=0)
 pay=R[col].to_numpy(float);ret=pay-1
 dates=R.date.astype(str).to_numpy()
 tg=multi_game_test(float(ret.mean()),(ret-ret.mean())/len(ret),R.games)
 td=test_values(float(ret.mean()),(ret-ret.mean())/len(ret),dates)
 ud=sorted(set(dates));half=len(ud)//2
 first=set(ud[:half]);second=set(ud[half:])
 f=np.array([d in first for d in dates]);s=np.array([d in second for d in dates])
 lodo=[]
 if len(ud)>1:
  for d in ud:
   lodo.append(float(ret[dates!=d].mean()))
 out=dict(tickets=int(len(R)),dates=len(ud),games=len(set(g for gs in R.games for g in gs)),
  first_date=ud[0],last_date=ud[-1],date_list=ud,
  hits=int(R.won.sum()),hit_rate=float(R.won.mean()),
  roi=float(ret.mean()),pnl=float(ret.sum()),
  posted_roi=float((R.won.astype(float)*R.mult-1).mean()),
  isotonic_roi=float((R.pay_iso-1).mean()) if 'pay_iso' in R else None,
  mean_ask=float(np.mean([np.mean(a) for a in R.asks])),
  median_posted_mult=float(R.mult.median()),
  mean_fill_ratio=float((R.effective/R.mult).mean()),
  t_game=tg['t'],t_date=td['t'],ex_top1=excl(pay,1),ex_top3=excl(pay,3),
  first_half=dict(dates=int(len(first)),tickets=int(f.sum()),roi=float(ret[f].mean()) if f.any() else None,
                  hit_rate=float(R.won.to_numpy()[f].mean()) if f.any() else None),
  second_half=dict(dates=int(len(second)),tickets=int(s.sum()),roi=float(ret[s].mean()) if s.any() else None,
                   hit_rate=float(R.won.to_numpy()[s].mean()) if s.any() else None),
  lodo_min=min(lodo) if lodo else None,lodo_max=max(lodo) if lodo else None,
  overlap_leg_share=float(R.overlap_legs.sum()/R.n_legs.sum()))
 if bootstrap:out['ci95']=boot(ret,dates)
 return out

def strategy(name,selector,K):
 key=f'strategy:{name}:{selector}:{K}'
 if key not in CACHE:
  D=pool(name)
  P=filtered(D) if selector=='filtered' else D[D.ask>=.80].copy()
  R=build(P,K,.85 if selector=='filtered' else .80)
  CACHE[key]=priced(R)
 return CACHE[key]

def matched_dates():
 a=set(pool('selected').game_date);b=set(pool('fullboard').game_date)
 return sorted(a&b)

def track1(s):
 configs={
  0:[('selected','baseline')],
  1:[('selected','filtered')],
  2:[('fullboard','baseline')],
  3:[('fullboard','filtered')],
  4:[('fullboard_unselected','baseline'),('fullboard_unselected','filtered')],
  5:[('fullboard_confirmed','baseline'),('fullboard_confirmed','filtered')],
  6:[('fullboard_liquid','baseline'),('fullboard_liquid','filtered')],
  7:[('selected_confirmed','baseline'),('selected_confirmed','filtered')],
  8:[('fullboard_props','baseline'),('fullboard_props','filtered')],
  9:[('selected_afl7_reproduction','baseline'),('selected_afl7_reproduction','filtered')]
 }[s]
 out={}
 common=set(matched_dates())
 for name,sel in configs:
  for K in [3,2,4]:
   W=strategy(name,sel,K)
   label=f'{name} | {sel} | K={K}'
   if len(W)==0:
    out[label]={'full':{'tickets':0}}
    logtest('T1','T1_selection',label+' | forward',[],[],[],kind='strategy')
    continue
   start=forward_start(name)
   periods={'full':W,'forward':W[W.date>=start].copy(),'matched':W[W.date.isin(common)].copy()}
   e={}
   for pn,R in periods.items():
    e[pn]=summarize(R)
    if len(R):
     for model,col in [('empirical','pay'),('isotonic','pay_iso')]:
      pay=R[col].to_numpy(float)
      isprimary=(name in ['selected','fullboard'] and K==3 and pn=='forward' and model=='empirical')
      logtest('T1','T1_selection',f'{label} | {pn} | {model}',pay-1,R.date,list(R.games),
       level=float(pay.mean()-1),kind='strategy' if pn=='forward' else 'diagnostic',
       shadow=name=='selected_afl7_reproduction',ex_top=excl(pay,1),ex_top3=excl(pay,3),
       primary=isprimary,forward=pn=='forward')
   if K==3:
    e['tickets']=W[['date','won','mult','effective','pay','asks','games','families','sides','leg_keys','overlap_legs']].to_dict('records')
   out[label]=e

 if s in [0,1,2,3]:
  name,sel=configs[0]
  D=pool(name)
  P=filtered(D) if sel=='filtered' else D[D.ask>=.80].copy()
  # Sensitivity: cap individual asks at 0.97 to avoid sub-1.1x tickets.
  P=P[P.ask<=.9700001].copy()
  for K in [3,2,4]:
   W=priced(build(P,K,.85 if sel=='filtered' else .80))
   label=f'{name} | {sel} | K={K} | ask<=0.97 sensitivity'
   if len(W)==0:
    out[label]={'full':{'tickets':0}};continue
   W=W[W.date>=forward_start(name)].copy()
   out[label]={'forward':summarize(W)}
   if len(W):
    pay=W.pay.to_numpy(float)
    logtest('T1','T1_capped_ask',label+' | forward | empirical',pay-1,W.date,list(W.games),
      level=float(pay.mean()-1),kind='strategy',ex_top=excl(pay,1),ex_top3=excl(pay,3))

 if s in [2,3]:
  sel='baseline' if s==2 else 'filtered'
  for K in [3,2,4]:
   A=strategy('selected',sel,K);B=strategy('fullboard',sel,K)
   if len(A)==0 or len(B)==0:continue
   M=A.merge(B,on='date',suffixes=('_s','_b'))
   if len(M)==0:continue
   diff=(M.pay_b-M.pay_s).to_numpy(float)
   gs=[tuple(sorted(set(a)|set(b))) for a,b in zip(M.games_s,M.games_b)]
   t=logtest('T1','T1_paired',f'fullboard minus selected | {sel} | K={K}',diff,M.date,gs,kind='diagnostic',forward=False)
   t['ci95']=boot(diff,M.date)
   out[f'paired | {sel} | K={K}']=dict(dates=len(M),selected_roi=float(M.pay_s.mean()-1),
      fullboard_roi=float(M.pay_b.mean()-1),difference=float(diff.mean()),ci95=t['ci95'],
      t_game=t['t_game'],t_date=t['t_date'],
      identical_tickets=int(sum(tuple(a)==tuple(b) for a,b in zip(M.leg_keys_s,M.leg_keys_b))))
 return out


BANDS2={'>=0.85':(.85,1.),'0.85-0.90':(.85,.90),'0.90-0.95':(.90,.95),'0.95+':(.95,1.)}

def t2_start():
 D=data('fullboard_legs.parquet')
 ds=sorted(D[D.sport!='NCAAB'].game_date.unique())
 return ds[8]

def evaluate_legs(D,label,mixed=False,shadow=False,primary=False):
 D=D.copy()
 if len(D)==0:
  logtest('T2','T2_empty',label+' | net ROI',[],[],[],kind='strategy',shadow=shadow)
  return dict(label=label,legs=0)
 D=D.sort_values(['game_date','leg_key'],kind='stable')
 D['resid']=D.hit-D.ask
 daily=D.groupby('game_date').agg(n=('hit','size'),res=('resid','sum')).sort_index()
 daily['pn']=daily.n.cumsum()-daily.n
 daily['pr']=daily.res.cumsum()-daily.res
 daily['adj']=daily.pr/(daily.pn+50.)
 D['pred']=np.clip(D.ask+D.game_date.map(daily.adj),0,1)
 start=t2_start()
 W=D[D.game_date>=start].copy()
 if len(W)==0:
  logtest('T2','T2_empty',label+' | net ROI',[],[],[],kind='strategy',shadow=shadow)
  return dict(label=label,legs=0)
 cost=W.ask+.07*W.ask*(1-W.ask)
 pay=(W.hit/cost).to_numpy(float)
 roi=pay-1
 edge=(W.hit-W.ask).to_numpy(float)
 dates=W.game_date.astype(str).to_numpy();games=W.game_key.astype(str).tolist()
 tr=logtest('T2','T2_direct',label+' | direct net ROI',roi,dates,games,level=float(roi.mean()),
   kind='strategy',shadow=shadow,ex_top=excl(pay,1),ex_top3=excl(pay,3),primary=primary)
 te=logtest('T2','T2_calibration',label+' | calibration edge above +0.52pp',edge-.0052,dates,games,
   level=float(roi.mean()),kind='calibration',shadow=shadow,ex_top=excl(pay,1),ex_top3=excl(pay,3),primary=primary)
 C=priced(build(W,3,.0,mixed=mixed))
 combo=summarize(C)
 if len(C):
  cp=C.pay.to_numpy(float)
  logtest('T2','T2_combo',label+' | 3-leg combo net ROI',cp-1,C.date,list(C.games),
    level=float(cp.mean()-1),kind='strategy',shadow=shadow,ex_top=excl(cp,1),ex_top3=excl(cp,3),primary=primary)
  ip=C.pay_iso.to_numpy(float)
  logtest('T2','T2_combo',label+' | 3-leg combo isotonic net ROI',ip-1,C.date,list(C.games),
    level=float(ip.mean()-1),kind='diagnostic',shadow=shadow,ex_top=excl(ip,1),ex_top3=excl(ip,3))
 else:
  logtest('T2','T2_combo',label+' | 3-leg combo net ROI',[],[],[],kind='strategy',shadow=shadow)

 ud=sorted(set(dates));h=len(ud)//2
 first=np.isin(dates,ud[:h]);second=~first
 combo.pop('date_list',None)
 return dict(label=label,legs=int(len(W)),games=int(W.game_key.nunique()),dates=len(ud),
   first_date=ud[0],last_date=ud[-1],shadow=bool(shadow),
   mean_ask=float(W.ask.mean()),hit_rate=float(W.hit.mean()),edge_pp=float(edge.mean()*100),
   edge_ci95_pp=[None if x is None else x*100 for x in boot(edge,dates,B=2000)],
   edge_threshold_t_game=te['t_game'],edge_threshold_t_date=te['t_date'],
   direct_roi=float(roi.mean()),direct_ci95=boot(roi,dates,B=2000),
   direct_t_game=tr['t_game'],direct_t_date=tr['t_date'],direct_ex_top1=excl(pay,1),
   first_half_edge_pp=float(edge[first].mean()*100) if first.any() else None,
   second_half_edge_pp=float(edge[second].mean()*100) if second.any() else None,
   first_half_roi=float(roi[first].mean()) if first.any() else None,
   second_half_roi=float(roi[second].mean()) if second.any() else None,
   brier_ask=float(np.mean((W.hit-W.ask)**2)),
   brier_walkforward=float(np.mean((W.hit-W.pred)**2)),
   mean_walkforward_prediction=float(W.pred.mean()),combo=combo)

def track2(s):
 B=data('fullboard_legs.parquet')
 B=B[(B.ask>=.85)&(B.ask<1)&(B.timing!='in_game')].copy()
 D=B[B.sport!='NCAAB'].copy()
 out={'forward_start':t2_start(),'groups':{}}
 G=out['groups']
 if s in [10,11,12]:
  side={10:'no',11:'yes',12:'mixed'}[s]
  X=D if side=='mixed' else D[D.side==side]
  for bn,(lo,hi) in BANDS2.items():
   Y=X[(X.ask>=lo)&(X.ask<hi)]
   label=f'ALL | {side} | {bn}'
   G[label]=evaluate_legs(Y,label,mixed=side=='mixed',primary=True)
  if s in [10,11]:
   for sp in ['NBA','NFL','NHL','NCAAF','MLB']:
    label=f'{sp} | {side} | >=0.85'
    Y=X[X.sport==sp]
    if len(Y):G[label]=evaluate_legs(Y,label)
 elif s==13:
  # Adaptive family selection using only earlier dates.
  D['sf']=D.sport+' | '+D.family
  chosen=[];decisions=[]
  for date in sorted(D.game_date.unique()):
   if date<t2_start():continue
   past=D[D.game_date<date]
   if len(past)==0:continue
   z=past.assign(res=past.hit-past.ask).groupby('sf').agg(n=('hit','size'),res=('res','sum'))
   z['adj']=z.res/(z.n+50)
   good=z[(z.n>=30)&(z.adj>=.0052)].index.tolist()
   today=D[(D.game_date==date)&D.sf.isin(good)]
   chosen.append(today)
   decisions.append(dict(date=date,families=good,training_max=str(past.game_date.max())))
   assert str(past.game_date.max())<date
  X=pd.concat(chosen,ignore_index=True) if chosen else D.iloc[:0]
  for side in ['mixed','no','yes']:
   Y=X if side=='mixed' else X[X.side==side]
   label=f'adaptive prior-date families | {side} | >=0.85'
   G[label]=evaluate_legs(Y,label,mixed=side=='mixed',primary=True)
  out['decisions']=decisions
  # Confirmed-pregame sensitivities.
  for side in ['no','yes','mixed']:
   Y=D[D.timing=='pregame']
   if side!='mixed':Y=Y[Y.side==side]
   label=f'confirmed pregame | {side} | >=0.85'
   G[label]=evaluate_legs(Y,label,mixed=side=='mixed')
  # NO minus YES contrast.
  W=D[D.game_date>=t2_start()]
  for bn,(lo,hi) in BANDS2.items():
   Y=W[(W.ask>=lo)&(W.ask<hi)]
   a=Y.side.eq('no').to_numpy();b=Y.side.eq('yes').to_numpy()
   if a.sum()>1 and b.sum()>1:
    y=(Y.hit-Y.ask).to_numpy(float)
    ma=y[a].mean();mb=y[b].mean()
    inf=np.zeros(len(y));inf[a]=(y[a]-ma)/a.sum();inf[b]=-(y[b]-mb)/b.sum()
    r=record('T2','T2_contrast',f'NO minus YES calibration | {bn}',float(ma-mb),inf,Y.game_date,Y.game_key,
             kind='diagnostic',extra={'forward':True})
    out.setdefault('contrasts',{})[bn]=r
 else:
  # Shards 14-19: sport/family partitions.
  fams=sorted(set(zip(B.sport,B.family)))
  groups=[fams[i::6] for i in range(6)]
  for sp,fa in groups[s-14]:
   X=B[(B.sport==sp)&(B.family==fa)]
   for side in ['mixed','no','yes']:
    Y=X if side=='mixed' else X[X.side==side]
    if len(Y)==0:continue
    label=f'{sp} | {fa} | {side} | >=0.85'
    # Family-level mixed means all legs; combo construction remains highest ask.
    G[label]=evaluate_legs(Y,label,mixed=False,shadow=sp=='NCAAB',primary=(side=='mixed' and sp!='NCAAB'))
 return out


METHODS=['flat','kelly_10','kelly_25','kelly_50','stop_2','stop_3','stop_5','stop_10','ratchet_50','compound']

def simulate(M,WIN,P,method):
 # M, WIN, P: paths x slates. Returns arrays and per-slate dollar profits.
 N,T=M.shape
 active=np.ones(N);bank=np.zeros(N);contrib=np.ones(N)
 peak=np.ones(N);maxdd=np.zeros(N)
 ruined=np.zeros(N,bool);busts=np.zeros(N);targets=np.zeros(N)
 profits=np.zeros((N,T));staked=np.zeros(N)
 restarting=method.startswith('stop_') or method=='ratchet_50'
 target=float(method.split('_')[1]) if method.startswith('stop_') else None
 for j in range(T):
  if restarting:
   need=active<=1e-12
   active[need]=1.;contrib[need]+=1.
  m=M[:,j];w=WIN[:,j]
  if method=='flat':stake=np.ones(N)
  elif method.startswith('kelly_'):
   frac=int(method.split('_')[1])/100
   full=np.where(m>1,(P[:,j]*m-1)/np.maximum(m-1,1e-12),0.)
   stake=active*np.minimum(.25,frac*np.maximum(full,0))
  else:stake=active.copy()
  pnl=stake*(m*w-1)
  staked+=stake;profits[:,j]=pnl
  active+=pnl
  lost=(stake>0)&(w==0)
  busts+=lost
  if method=='ratchet_50':
   take=np.where(pnl>0,.5*pnl,0.)
   active-=take;bank+=take
  if target is not None:
   hit=active>=target-1e-12
   bank[hit]+=active[hit];active[hit]=0.;targets+=hit
   # Next iteration restarts; mark restart by setting active to zero.
  equity=1+active+bank-contrib
  peak=np.maximum(peak,equity)
  dd=np.where(peak>0,(peak-equity)/peak,0.)
  maxdd=np.maximum(maxdd,dd)
  ruined|=equity<=1e-12
 wealth=active+bank
 return dict(wealth=wealth,contributions=contrib,net_profit=wealth-contrib,equity=1+wealth-contrib,
   maxdd=maxdd,ruined=ruined,busts=busts,targets=targets,profits=profits,staked=staked,bank=bank)

def ratio_stats(x):
 x=np.asarray(x,float)
 mean=x.mean(axis=-1);sd=x.std(axis=-1,ddof=1)
 down=np.sqrt(np.mean(np.minimum(x,0)**2,axis=-1))
 sh=np.divide(mean,sd,out=np.full_like(mean,np.nan,dtype=float),where=sd>1e-12)
 so=np.divide(mean,down,out=np.full_like(mean,np.nan,dtype=float),where=down>1e-12)
 return sh,so

def nanmed(x):
 x=np.asarray(x,float);x=x[np.isfinite(x)]
 return float(np.median(x)) if len(x) else None

def track3(s):
 configs={
 20:('selected','baseline'),21:('selected','filtered'),
 22:('fullboard','baseline'),23:('fullboard','filtered'),
 24:('fullboard_unselected','baseline'),25:('fullboard_unselected','filtered'),
 26:('fullboard_confirmed','filtered'),27:('selected_confirmed','filtered')}
 name,sel=configs[s]
 W=strategy(name,sel,3)
 if len(W)==0:return {'pool':name,'selector':sel,'tickets':0}
 W=W[W.date>=forward_start(name)].reset_index(drop=True)
 if len(W)==0:return {'pool':name,'selector':sel,'tickets':0}
 N=5000;T=len(W)
 rng=np.random.default_rng(800+s)
 # Resample complete dates; every leg of a ticket remains together.
 ix=rng.integers(0,T,size=(N,T))
 out={'pool':name,'selector':sel,'tickets':T,'dates':int(W.date.nunique()),
      'games':len(set(g for gs in W.games for g in gs)),'draws':N,'scenarios':{}}
 for scenario in ['walkforward','0.960','0.977','0.984']:
  mult=W.mult.to_numpy(float)
  if scenario=='walkforward':m=W.effective.to_numpy(float)
  else:
   ratio=float(scenario)
   m=np.where((mult>=1.1)&(mult<5),mult*ratio,W.effective.to_numpy(float))
  win=W.won.to_numpy(float);p=W.p_est.to_numpy(float)
  sc={}
  for method in METHODS:
   sim=simulate(m[ix],win[ix],p[ix],method)
   hist=simulate(m[None,:],win[None,:],p[None,:],method)
   sh,so=ratio_stats(sim['profits']);hs,ho=ratio_stats(hist['profits'])
   net=sim['net_profit']
   r=dict(median_ending_wealth=float(np.median(sim['wealth'])),
     mean_ending_wealth=float(np.mean(sim['wealth'])),
     wealth_p05=float(np.quantile(sim['wealth'],.05)),wealth_p95=float(np.quantile(sim['wealth'],.95)),
     median_contributions=float(np.median(sim['contributions'])),
     median_net_profit=float(np.median(net)),mean_net_profit=float(np.mean(net)),
     median_equity=float(np.median(sim['equity'])),
     p_profit=float(np.mean(net>1e-12)),p_ruin=float(sim['ruined'].mean()),
     p_any_bust=float((sim['busts']>0).mean()),
     median_max_drawdown=float(np.median(sim['maxdd'])),
     p95_max_drawdown=float(np.quantile(sim['maxdd'],.95)),
     p_drawdown_ge_50=float((sim['maxdd']>=.5).mean()),
     median_sharpe=nanmed(sh),median_sortino=nanmed(so),
     mean_targets_hit=float(sim['targets'].mean()),
     historical=dict(ending_wealth=float(hist['wealth'][0]),contributions=float(hist['contributions'][0]),
       net_profit=float(hist['net_profit'][0]),equity=float(hist['equity'][0]),
       max_drawdown=float(hist['maxdd'][0]),sharpe=nanmed(hs),sortino=nanmed(ho),
       banked=float(hist['bank'][0])))
   sc[method]=r
   hp=hist['profits'][0]
   # Portfolio returns are diagnostic; the underlying ticket test determines promotion.
   logtest('T3','T3_portfolio',f'{name} | {sel} | K=3 | {scenario} | {method}',hp,W.date,list(W.games),
      level=float(hp.mean()),kind='portfolio_diagnostic',
      extra={'median_net_profit_mc':r['median_net_profit'],'p_profit_mc':r['p_profit']})
  out['scenarios'][scenario]=sc
 return out


def rfq_features(R):
 X=pd.DataFrame(index=R.index)
 X['log_mult']=np.log(R.posted_mult.astype(float))
 X['log_legs']=np.log(R.n_legs.astype(float))
 sp=R.sports.fillna('').astype(str)
 X['sport_NBA']=(sp=='NBA').astype(float)
 X['sport_NFL']=(sp=='NFL').astype(float)
 X['sport_NHL']=(sp=='NHL').astype(float)
 X['cross_sport']=sp.str.contains(r'\+').astype(float)
 X['min_ask']=R.min_ask.astype(float)
 X['std_ask']=R.std_ask.astype(float)
 X['same_game']=R.same_game.astype(float)
 X['log_quotes']=np.log1p(R.all_quotes_count.astype(float))
 X['dow_sin']=np.sin(2*np.pi*R.day_of_week/7)
 X['dow_cos']=np.cos(2*np.pi*R.day_of_week/7)
 X['log_volume']=np.log1p(R.slate_volume.astype(float))
 X['is_quote']=(R.kind=='quote').astype(float)
 return X

BASE=['log_mult']
STRUCT=BASE+['log_legs','sport_NBA','sport_NFL','sport_NHL','cross_sport','min_ask','std_ask','same_game']
FULL=STRUCT+['log_quotes','dow_sin','dow_cos','log_volume','is_quote']

def fit_predict(train,test,cols,model):
 from sklearn.pipeline import make_pipeline
 from sklearn.impute import SimpleImputer
 from sklearn.preprocessing import StandardScaler
 from sklearn.linear_model import Ridge
 from sklearn.ensemble import HistGradientBoostingRegressor
 from sklearn.tree import DecisionTreeRegressor
 X=rfq_features(train)[cols];Z=rfq_features(test)[cols]
 y=train.ratio.to_numpy(float)
 if model=='ridge':
  est=make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),StandardScaler(),Ridge(alpha=10.))
 elif model=='tree':
  est=make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),DecisionTreeRegressor(max_depth=3,min_samples_leaf=12,random_state=8))
 elif model=='hgb':
  est=make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),
    HistGradientBoostingRegressor(max_depth=2,max_iter=60,learning_rate=.06,min_samples_leaf=12,l2_regularization=1.,random_state=8))
 else:raise ValueError(model)
 est.fit(X,y)
 return np.clip(est.predict(Z),.01,1.5),est

def metrics(y,p):
 y=np.asarray(y,float);p=np.asarray(p,float)
 if len(y)==0:return {'n':0}
 sse=float(np.sum((y-p)**2));sst=float(np.sum((y-y.mean())**2))
 return dict(n=len(y),r2=float(1-sse/sst) if sst>0 else None,mae=float(np.mean(np.abs(y-p))),
             rmse=float(np.sqrt(np.mean((y-p)**2))))

def rfq_games(R):
 out=[]
 for r in R.itertuples():
  if isinstance(r.game_keys,str) and r.game_keys:out.append(tuple(r.game_keys.split('|')))
  else:out.append(('rfq:'+str(r.key),))
 return out

def classification(y,p):
 from sklearn.metrics import roc_auc_score
 y=np.asarray(y,float);p=np.asarray(p,float)
 high=y>=.97;low=y<.90;extreme=high|low
 accept=p>=.97;reject=p<.90
 out=dict(n=int(len(y)),actual_high=int(high.sum()),actual_low=int(low.sum()),
  predicted_high=int(accept.sum()),predicted_low=int(reject.sum()),
  high_precision=float(high[accept].mean()) if accept.any() else None,
  high_recall=float(accept[high].mean()) if high.any() else None,
  low_precision=float(low[reject].mean()) if reject.any() else None,
  low_recall=float(reject[low].mean()) if low.any() else None,
  high_among_low_actual=int((accept&low).sum()),
  mean_ratio_predicted_high=float(y[accept].mean()) if accept.any() else None,
  mean_ratio_predicted_low=float(y[reject].mean()) if reject.any() else None,
  auc_high_vs_low=None,balanced_accuracy_extreme=None)
 if extreme.sum()>1 and high.sum()>0 and low.sum()>0:
  out['auc_high_vs_low']=float(roc_auc_score(high[extreme].astype(int),p[extreme]))
  pred=p[extreme]>=.935
  out['balanced_accuracy_extreme']=float(.5*(pred[high[extreme]].mean()+(~pred[low[extreme]]).mean()))
 return out

def track4(s):
 R=data('rfq_features.parquet').copy()
 R=R.sort_values(['date','kind','key'],kind='stable').reset_index(drop=True)
 assert R.sports.map(lambda x:all(v in CORE for v in str(x).split('+'))).all()
 configs={
 28:('combined','short_1.1_5x'),
 29:('fills','short_1.1_5x'),
 30:('quotes','short_1.1_5x'),
 31:('combined','short_2_to_5_legs'),
 32:('combined_ex_ncaab','short_1.1_5x'),
 33:('combined','short_under_10x'),
 34:('fills_explicit','short_under_10x'),
 35:('combined','all_multipliers')}
 ds,scope=configs[s]
 if ds=='fills':R=R[R.kind=='fill']
 elif ds=='quotes':R=R[R.kind=='quote']
 elif ds=='fills_explicit':R=R[(R.kind=='fill')&(R.posted_source!='reconstructed_leg_asks')]
 else:R=R[~((R.kind=='quote')&R.overlaps_fill.fillna(False).astype(bool))]
 if ds=='combined_ex_ncaab':R=R[~R.sports.str.split('+').map(lambda x:'NCAAB' in x)]
 R=R.reset_index(drop=True)

 def shortmask(D):
  if scope=='short_1.1_5x':return (D.posted_mult>=1.1)&(D.posted_mult<5)
  if scope=='short_2_to_5_legs':return D.n_legs.between(2,5)
  if scope=='short_under_10x':return (D.posted_mult>=1.1)&(D.posted_mult<10)
  return pd.Series(True,index=D.index)

 models={
  'ridge_multiplier':(BASE,'ridge'),
  'ridge_structural':(STRUCT,'ridge'),
  'ridge_full':(FULL,'ridge'),
  'tree_full':(FULL,'tree'),
  'boost_full':(FULL,'hgb'),
  'short_trained_ridge_full':(FULL,'ridge')}
 preds=[];folds=[]
 for date in sorted(R.date.unique()):
  train=R[R.date<date]
  test=R[(R.date==date)&shortmask(R)]
  if len(test)==0 or len(train)<20 or train.date.nunique()<3:continue
  assert train.date.max()<date
  c=Curve(train)
  fold=test.copy()
  fold['pred_empirical']=c(test.posted_mult.to_numpy(float),'empirical')
  fold['pred_isotonic']=c(test.posted_mult.to_numpy(float),'isotonic')
  for name,(cols,model) in models.items():
   tr=train
   if name.startswith('short_trained'):
    tr=train[shortmask(train)]
    if len(tr)<15:
     fold['pred_'+name]=fold['pred_empirical']
     continue
   p,_=fit_predict(tr,test,cols,model)
   fold['pred_'+name]=p
  fold['training_max']=str(train.date.max())
  preds.append(fold)
  folds.append(dict(date=str(date),train_n=len(train),train_max=str(train.date.max()),test_n=len(test)))

 out=dict(dataset=ds,scope=scope,rows=len(R),scope_rows=int(shortmask(R).sum()),
   fills=int((R.kind=='fill').sum()),quotes=int((R.kind=='quote').sum()),folds=folds)
 if not preds:
  out['oos_rows']=0;return out
 P=pd.concat(preds,ignore_index=True)
 y=P.ratio.to_numpy(float);games=rfq_games(P)
 out.update(oos_rows=len(P),oos_dates=int(P.date.nunique()),oos_fills=int((P.kind=='fill').sum()),
   oos_quotes=int((P.kind=='quote').sum()),models={})
 base_err=np.abs(y-P.pred_empirical.to_numpy(float))
 for name in ['empirical','isotonic']+list(models):
  p=P['pred_'+name].to_numpy(float)
  met=metrics(y,p);met['classification']=classification(y,p)
  imp=base_err-np.abs(y-p)
  if name!='empirical':
   t=logtest('T4','T4_prediction',f'{ds} | {scope} | {name} | MAE improvement vs empirical',
      imp,P.date,games,kind='diagnostic',shadow=False)
   met.update(mae_improvement=float(imp.mean()),mae_improvement_ci95=boot(imp,P.date,B=2000),
      t_game=t['t_game'],t_date=t['t_date'])
  # Test separation between predicted high and predicted low classes.
  hi=p>=.97;lo=p<.90
  if hi.sum()>=2 and lo.sum()>=2:
   use=hi|lo
   diff=float(y[hi].mean()-y[lo].mean())
   inf=np.zeros(len(y))
   # Use a transformed influence vector; logtest expects raw observations.
   # Record via a custom influence calculation below.
   inf[hi]=(y[hi]-y[hi].mean())/hi.sum()
   inf[lo]=-(y[lo]-y[lo].mean())/lo.sum()
   gg=[g for g,u in zip(games,use) if u]
   tg=multi_game_test(diff,inf[use],gg);td=test_values(diff,inf[use],P.date.to_numpy()[use])
   ps=[tg['p'],td['p']]
   LEDGER.append(dict(version='AFL-8',track='T4',shard=SHARD,family='T4_rule',
     hypothesis=f'{ds} | {scope} | {name} | predicted high minus predicted low fill ratio',
     kind='diagnostic',effect=diff,level_effect=None,t_game=tg['t'],t_date=td['t'],p_game=ps[0],p_date=ps[1],
     p_conservative=max(ps) if all(v is not None for v in ps) else None,
     n=int(use.sum()),games=len(set(g for gs in gg for g in gs)),dates=int(P.date[use].nunique()),
     shadow=False,primary=False,ev_ex_top_payout=None,ev_ex_top3_payout=None,forward=True))
   met['separation']=dict(difference=diff,t_game=tg['t'],t_date=td['t'])
  else:
   logtest('T4','T4_rule',f'{ds} | {scope} | {name} | predicted high minus predicted low fill ratio',
      [],[],[],kind='diagnostic')
  out['models'][name]=met

 # Incremental feature-group ablations on the primary shard.
 if s==28:
  groups={
   'leg_count':['log_legs'],
   'sport_mix':['sport_NBA','sport_NFL','sport_NHL','cross_sport'],
   'ask_dispersion':['min_ask','std_ask'],
   'same_game':['same_game'],
   'quote_count':['log_quotes'],
   'day_and_volume':['dow_sin','dow_cos','log_volume']}
  out['ablations']={}
  for gname,cols in groups.items():
   pp=[]
   for date in sorted(P.date.unique()):
    train=R[R.date<date];test=P[P.date==date]
    p,_=fit_predict(train,test,BASE+cols,'ridge');pp.extend(p.tolist())
   pp=np.array(pp)
   met=metrics(y,pp)
   ridgebase=P.pred_ridge_multiplier.to_numpy(float)
   imp=np.abs(y-ridgebase)-np.abs(y-pp)
   t=logtest('T4','T4_ablation',f'{ds} | {scope} | add {gname} | MAE improvement vs multiplier ridge',
      imp,P.date,games,kind='diagnostic')
   met.update(mae_improvement_vs_multiplier_ridge=float(imp.mean()),t_game=t['t_game'],t_date=t['t_date'])
   out['ablations'][gname]=met

  # Descriptive coefficients from the final full model; not used for OOS predictions.
  _,est=fit_predict(R,R.iloc[:1],FULL,'ridge')
  names=est[0].get_feature_names_out(FULL)
  coef=est[-1].coef_
  out['descriptive_standardized_coefficients']={str(n):float(c) for n,c in zip(names,coef)}

  S=R[shortmask(R)].copy()
  S['sport_mix']=np.where(S.sports.str.contains(r'\+'),'cross-sport',S.sports)
  S['game_structure']=S.same_game.map({0.:'cross-game',1.:'same-game'}).fillna('unknown')
  S['leg_group']=pd.cut(S.n_legs,[1,2,3,5,10,1000],labels=['2','3','4-5','6-10','11+']).astype(str)
  S['quote_group']=pd.cut(S.all_quotes_count,[-.1,2,5,10,10000],labels=['0-2','3-5','6-10','11+']).astype(str).replace('nan','unknown')
  S['weekend']=np.where(S.day_of_week>=5,'weekend','weekday')
  desc={}
  for c in ['leg_group','sport_mix','game_structure','quote_group','weekend','kind']:
   desc[c]={str(k):dict(n=int(len(g)),dates=int(g.date.nunique()),median_ratio=float(g.ratio.median()),
      mean_ratio=float(g.ratio.mean()),high_share=float((g.ratio>=.97).mean()),low_share=float((g.ratio<.90).mean()))
      for k,g in S.groupby(c)}
  out['descriptive_short']=desc
  out['feature_coverage']={c:dict(all=int(R[c].notna().sum()),short=int(S[c].notna().sum())) for c in
    ['n_legs','sports','min_ask','std_ask','same_game','all_quotes_count','day_of_week','slate_volume']}
 return out

def main():
 global SHARD
 ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=None);a=ap.parse_args()
 SHARD=a.shard if a.shard is not None else int(os.environ.get('AGENT37_SHARD_INDEX','0'))
 t0=time.time();OUT.mkdir(parents=True,exist_ok=True)
 res={'shard':SHARD,'version':'AFL-8'}
 try:
  base=find('fullboard_legs.parquet').parent
  verification={};dropped=0
  for p in sorted(base.iterdir()):
   low=p.name.lower()
   assert not any(x in low for x in ['.db','.sqlite','-wal','-shm','api_key']),p.name
   if p.suffix=='.parquet':
    df=pd.read_parquet(p);checks={}
    for c in ['game_date','slate_date_ticket','date','max_game_date']:
     if c in df:
      v=df[c].dropna().astype(str)
      bad=int((v>='2026-12-27').sum());dropped+=bad
      assert bad==0,(p.name,c,bad)
      checks[c]={'max':str(v.max()) if len(v) else None,'rows_after_cutoff':bad}
    if 'sport' in df:assert set(df.sport.dropna()).issubset(set(CORE)),p.name
    verification[p.name]={'rows':len(df),'dates':checks}
  legs=pd.concat([data('selected_legs.parquet')[['game_key','game_date']],data('fullboard_legs.parquet')[['game_key','game_date']]])
  res['data']=dict(max_game_date=str(legs.game_date.max()),rows_ge_2026_12_27=dropped,
    final_holdout_rows=int(((legs.game_date>='2026-12-28')&(legs.game_date<='2027-02-25')).sum()),
    games_spanning_dates=int((legs.groupby('game_key').game_date.nunique()>1).sum()),verification=verification)
  if 0<=SHARD<=9:res['track']='T1';res['result']=track1(SHARD)
  elif 10<=SHARD<=19:res['track']='T2';res['result']=track2(SHARD)
  elif 20<=SHARD<=27:res['track']='T3';res['result']=track3(SHARD)
  elif 28<=SHARD<=35:res['track']='T4';res['result']=track4(SHARD)
  else:raise ValueError('bad shard')
  res['ledger']=LEDGER;res['status']='ok'
 except Exception as e:
  res['status']='error';res['error']=repr(e);res['traceback']=traceback.format_exc()
 res['seconds']=time.time()-t0
 save('result.json',res)
 print(json.dumps({'shard':SHARD,'status':res['status'],'seconds':res['seconds'],'error':res.get('error')}))
 if res['status']!='ok':sys.exit(1)

if __name__=='__main__':main()
