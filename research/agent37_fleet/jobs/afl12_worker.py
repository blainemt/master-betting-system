#!/usr/bin/env python3
"""AFL-12 research/paper only. Hard cutoff 2026-12-26."""
import sys,argparse,json,math,os,time,warnings,itertools,collections,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from scipy import stats,optimize
warnings.filterwarnings('ignore')

IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'))
OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'))
MAXD='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
LEDGER=[];SHARD=-1;CACHE={};FOLDS=[]
EPS=1e-8

def find(name):
 h=sorted(IN.rglob(name))
 if not h:raise FileNotFoundError(name)
 return h[0]

def clean_json(o):
 if isinstance(o,dict):return {str(k):clean_json(v) for k,v in o.items()}
 if isinstance(o,(list,tuple)):return [clean_json(v) for v in o]
 if isinstance(o,np.ndarray):return clean_json(o.tolist())
 if isinstance(o,np.integer):return int(o)
 if isinstance(o,np.bool_):return bool(o)
 if isinstance(o,(float,np.floating)):return float(o) if np.isfinite(o) else None
 if o is pd.NA or o is pd.NaT:return None
 return o

def save(name,obj):
 with open(OUT/name,'w') as f:json.dump(clean_json(obj),f,indent=1,default=str)

def verify_inputs():
 v={}
 for p in sorted(IN.rglob('*')):
  if not p.is_file():continue
  low=p.name.lower()
  assert not any(x in low for x in ['.db','.sqlite','-wal','-shm','api_key']),p
  if p.suffix=='.parquet':
   import pyarrow.parquet as pq
   names=pq.ParquetFile(p).schema_arrow.names
   cols=[c for c in ['game_date','history_date','sb_date','date','max_game_date','sport'] if c in names]
   d=pd.read_parquet(p,columns=cols) if cols else pd.DataFrame()
   info={'rows':pq.ParquetFile(p).metadata.num_rows,'dates':{}}
   for c in cols:
    if c=='sport':
     assert set(d[c].dropna())<=set(CORE),(p,set(d[c].dropna()))
     continue
    s=d[c].dropna().astype(str).str[:10]
    bad=int((s>='2026-12-27').sum())
    assert bad==0,(p,c,bad)
    info['dates'][c]={'max':str(s.max()) if len(s) else None,'rows_ge_2026_12_27':bad}
   assert not any(any(b in c.lower() for b in ['star_absent','co_star','ctg_team','cla-093']) for c in names)
   v[p.name]=info
 return v

def data(name):
 if name not in CACHE:
  d=pd.read_parquet(find(name))
  if 'game_date' in d:
   d=d[d.game_date.astype(str)<=MAXD].copy()
   assert (d.game_date.astype(str)>='2026-12-27').sum()==0
  CACHE[name]=d.reset_index(drop=True)
 return CACHE[name]

def cluster(effect,inf,labels):
 inf=np.asarray(inf,float)
 codes,uni=pd.factorize(pd.Series(labels).astype(str),sort=False)
 G=len(uni)
 if len(inf)<3 or G<2:return None,None
 sums=np.bincount(codes,weights=inf,minlength=G)
 se=math.sqrt(float((sums**2).sum())*G/(G-1))
 if se<=1e-14:return None,None
 t=float(effect/se)
 return t,float(2*stats.t.sf(abs(t),G-1))

def ratio(pay,cost):
 return float(np.sum(pay)/np.sum(cost)-1) if len(pay) and np.sum(cost)>0 else None

def logdiag(track,family,hyp,D,y,forward=True,extra=None):
 y=np.asarray(y,float);ok=np.isfinite(y)
 d=D.iloc[np.flatnonzero(ok)] if len(D) else D
 y=y[ok]
 row=dict(version='AFL-12',track=track,shard=SHARD,family=family,hypothesis=hyp,kind='diagnostic',
   effect=None,level_effect=None,t_game=None,t_date=None,p_game=None,p_date=None,p_conservative=None,
   n=int(len(y)),games=int(d.game_key.nunique()) if len(d) else 0,dates=int(d.game_date.nunique()) if len(d) else 0,
   shadow=bool(len(d) and (d.sport=='NCAAB').any()),forward=bool(forward),primary=False,ev_ex_top_payout=None)
 if len(y):
  m=float(y.mean());inf=(y-m)/len(y)
  tg,pg=cluster(m,inf,d.game_key);td,pd_=cluster(m,inf,d.game_date)
  row.update(effect=m,t_game=tg,t_date=td,p_game=pg,p_date=pd_,p_conservative=max(pg,pd_) if pg is not None and pd_ is not None else None)
 if extra:row.update(extra)
 LEDGER.append(row)
 return row

def evaluate(D,track,family,hyp,price=None,pay=None,fee=0.,kind='strategy',forward=True,primary=False,extra=None,log=True):
 """One contract per row unless price/pay are supplied as per-ticket dollar cost and payout."""
 D=D.reset_index(drop=True)
 if price is None:price=D['price'].to_numpy(float) if 'price' in D else np.array([])
 price=np.asarray(price,float)
 if pay is None:pay=D['hit'].to_numpy(float) if 'hit' in D else np.array([])
 pay=np.asarray(pay,float)
 ok=np.isfinite(price)&np.isfinite(pay)&(price>0)
 D=D.loc[ok].reset_index(drop=True);price=price[ok];pay=pay[ok]
 n=len(D)
 base=dict(version='AFL-12',track=track,shard=SHARD,family=family,hypothesis=hyp,kind=kind,
   effect=None,level_effect=None,t_game=None,t_date=None,p_game=None,p_date=None,p_conservative=None,
   n=n,games=0,dates=0,shadow=False,forward=bool(forward),primary=bool(primary),ev_ex_top_payout=None)
 if n==0:
  if log:LEDGER.append(base| (extra or {}))
  return dict(n=0)
 cost=price+fee*price*(1-price)
 r=ratio(pay,cost)
 inf=(pay-(1+r)*cost)/cost.sum()
 dates=D.game_date.astype(str).to_numpy();games=D.game_key.astype(str).to_numpy()
 tg,pg=cluster(r,inf,games);td,pd_=cluster(r,inf,dates)
 ud=np.array(sorted(set(dates)));first=np.isin(dates,ud[:len(ud)//2])
 top=int(np.argmax(np.where(pay>0,pay/cost,-np.inf)))
 keep=np.ones(n,bool);keep[top]=False
 ex=ratio(pay[keep],cost[keep])
 agg=pd.DataFrame({'d':dates,'p':pay,'c':cost}).groupby('d').sum()
 lodo=((agg.p.sum()-agg.p)/(agg.c.sum()-agg.c)-1).to_numpy() if len(ud)>1 else np.array([])
 wins=int((pay>0).sum())
 out=dict(n=n,games=int(len(set(games))),dates=int(len(ud)),wins=wins,losses=int(n-wins),
   hit_rate=float(wins/n),mean_price=float(price.mean()),roi=r,profit=float((pay-cost).sum()),
   cost=float(cost.sum()),t_game=tg,t_date=td,ex_top=ex,
   first_half_roi=ratio(pay[first],cost[first]),second_half_roi=ratio(pay[~first],cost[~first]),
   lodo_min=float(np.nanmin(lodo)) if len(lodo) else None,lodo_max=float(np.nanmax(lodo)) if len(lodo) else None)
 if log:
  base.update(effect=r,level_effect=r,t_game=tg,t_date=td,p_game=pg,p_date=pd_,
    p_conservative=max(pg,pd_) if pg is not None and pd_ is not None else None,
    games=out['games'],dates=out['dates'],shadow=bool((D.sport=='NCAAB').any()),ev_ex_top_payout=ex,
    hit_rate=out['hit_rate'],losses=out['losses'],lodo_min=out['lodo_min'],lodo_max=out['lodo_max'],
    first_half_roi=out['first_half_roi'],second_half_roi=out['second_half_roi'])
  if extra:base.update(extra)
  LEDGER.append(base)
 return out

class Seq:
 def __init__(self):
  C=data('contracts.parquet').copy();E=data('quote_events.parquet')
  assert C.cid.is_unique
  assert (C.groupby('game_key').game_date.nunique()==1).all()
  self.C=C
  self.cid=E.cid.to_numpy(np.int32)
  self.t=E.t.to_numpy(float)
  def dec(c):
   a=E[c].to_numpy()
   return np.where(a<0,np.nan,a/10000.)
  self.bid=dec('bid');self.ask=dec('ask');self.low=dec('trade_low');self.last=dec('college_last')
  self.src=E.src.to_numpy()
  self.tip=C.tip.to_numpy(float)[self.cid]
  assert (self.t<self.tip).all()
  n=len(C)
  self.start=np.searchsorted(self.cid,np.arange(n),side='left')
  self.end=np.searchsorted(self.cid,np.arange(n),side='right')
  self.mid=(self.bid+self.ask)/2

def seq():
 if '_seq' not in CACHE:CACHE['_seq']=Seq()
 return CACHE['_seq']

WINDOWS={'180-60m':(180,60),'90-30m':(90,30),'60-15m':(60,15)}

def entries(S,window):
 hi,lo=WINDOWS[window]
 m=(S.tip-S.t)/60
 ok=(m<=hi+EPS)&(m>lo-EPS)&(m>0)&(S.bid>0)&(S.ask<1)&(S.ask>=S.bid-EPS)&(S.ask>=.05-EPS)
 idx=np.flatnonzero(ok)
 # Earliest valid quote in the window; independent of prices and outcomes.
 _,u=np.unique(S.cid[idx],return_index=True)
 return idx[u]

def limit_price(bid,ask,placement):
 if placement=='bid':p=bid.copy()
 elif placement=='bid+0.01':p=bid+.01
 elif placement=='mid':p=(bid+ask)/2
 else:raise ValueError(placement)
 return np.round(p,4)

def simulate(S,idx,placement='bid',guard='tipoff',rule='cross',fade=False):
 """Simulate resting buys. Fill is evaluated before cancellation at the same observation."""
 idx=np.asarray(idx,np.int64);n=len(idx)
 def book(j,valid):
  jj=np.where(valid,j,0)
  b=S.bid[jj].copy();a=S.ask[jj].copy();lo=S.low[jj].copy();la=S.last[jj].copy()
  if fade:
   b,a=1-a,1-b
   lo=np.full(len(jj),np.nan) # filled below by caller-independent conversion
   la=1-la
  return b,a,lo,la

 # For fades, trade lows must be derived from the opposite side's stored trades.
 if fade:
  return simulate_fade(S,idx,placement,guard,rule)

 b0=S.bid[idx].copy();a0=S.ask[idx].copy()
 lim=limit_price(b0,a0,placement)
 valid=(lim>0)&(lim<a0-EPS)&(lim<1)
 mid0=(b0+a0)/2
 filled=np.zeros(n,bool);active=valid.copy();cancelled=np.zeros(n,bool);replaced=np.zeros(n,bool)
 ft=np.full(n,np.nan);fp=lim.copy()
 end=S.end[S.cid[idx]]
 drop=.03 if '3c' in guard else .05 if '5c' in guard else None
 step=0
 while active.any():
  step+=1
  act=np.flatnonzero(active)
  j=idx[act]+step
  within=j<end[act]
  active[act[~within]]=False
  act=act[within];j=j[within]
  if not len(act):break
  assert (S.t[j]>S.t[idx[act]]).all()
  assert (S.t[j]<S.tip[j]).all()
  b=S.bid[j];a=S.ask[j];lo=S.low[j]
  L=lim[act]
  cross=np.isfinite(a)&(a<=L+EPS)
  trade=np.isfinite(lo)&(lo<=L+EPS)
  if rule=='cross':f=cross
  elif rule=='touch':
   la=S.last[j]
   f=(np.isfinite(b)&(b<L-EPS))|trade|(np.isfinite(la)&(la<=L+EPS))
  elif rule=='strict':f=cross|trade
  else:raise ValueError(rule)
  fi=act[f]
  filled[fi]=True;ft[fi]=S.t[j[f]];fp[fi]=lim[fi];active[fi]=False
  if drop is not None:
   m=(b+a)/2
   trigger=(~f)&np.isfinite(m)&(m<=mid0[act]-drop+EPS)
   ti=act[trigger]
   if len(ti):
    if guard.startswith('replace'):
     first=ti[~replaced[ti]]
     second=ti[replaced[ti]]
     active[second]=False;cancelled[second]=True
     if len(first):
      jj=idx[first]+step
      nb=S.bid[jj];na=S.ask[jj]
      nl=limit_price(nb,na,placement)
      good=np.isfinite(nl)&(nl>0)&(nl<na-EPS)
      lim[first[good]]=nl[good]
      mid0[first[good]]=(nb[good]+na[good])/2
      replaced[first[good]]=True
      active[first[~good]]=False;cancelled[first[~good]]=True
    else:
     active[ti]=False;cancelled[ti]=True
 return dict(valid=valid,filled=filled,limit=fp,initial_limit=limit_price(b0,a0,placement),fill_t=ft,cancelled=cancelled,replaced=replaced)

def frame(S,idx,fade=False):
 C=S.C.iloc[S.cid[idx]].reset_index(drop=True).copy()
 C['event_idx']=idx
 C['t0']=S.t[idx]
 C['bid']=S.bid[idx];C['ask']=S.ask[idx]
 if fade:
  C['bid'],C['ask']=1-S.ask[idx],1-S.bid[idx]
  C['hit']=1-C.hit
  C['side']=C.side.map({'yes':'no','no':'yes'})
 C['mid_prob']=(C.bid+C.ask)/2
 C['spread']=(C.ask-C.bid).round(4)
 C['minutes_to_tip']=(C.tip-C.t0)/60
 C['n_subsequent']=S.end[S.cid[idx]]-idx-1
 return C



import re

def validq(S):
 return (S.bid>0)&(S.ask<1)&(S.ask>=S.bid-EPS)&(S.t<S.tip)

def first_per_contract(S,idx):
 idx=np.asarray(idx,np.int64)
 if not len(idx):return idx
 _,u=np.unique(S.cid[idx],return_index=True)
 return idx[np.sort(u)]

def prepare(S):
 if hasattr(S,'_prepared'):return
 ok=validq(S)
 n=len(S.t)
 cs=np.r_[0,np.cumsum(ok.astype(np.int64))]
 S.remaining=cs[S.end[S.cid]]-cs[np.arange(n)+1]
 q=np.flatnonzero(ok)
 st=first_per_contract(S,q)
 S.initial=np.full(len(S.C),-1,np.int64)
 S.initial[S.cid[st]]=st
 S.ok=ok
 S._prepared=True

def sim12(S,idx,placement='bid',drop=None,rule='cross',cancel_first=False,deadline=None):
 idx=np.asarray(idx,np.int64);n=len(idx)
 lim=np.round(S.bid[idx]+(.01 if placement=='bid+0.01' else 0),4)
 valid=(lim>0)&(lim<S.ask[idx]-EPS)&(lim<1)&np.isfinite(lim)
 mid0=S.mid[idx].copy()
 filled=np.zeros(n,bool);active=valid.copy();cancelled=np.zeros(n,bool);ambiguous=np.zeros(n,bool)
 ft=np.full(n,np.nan)
 end=S.end[S.cid[idx]]
 step=0
 while active.any():
  step+=1
  act=np.flatnonzero(active);j=idx[act]+step
  within=j<end[act]
  active[act[~within]]=False
  act=act[within];j=j[within]
  if not len(act):break
  assert (S.t[j]>S.t[idx[act]]).all()
  assert (S.t[j]<S.tip[j]).all()
  if deadline is not None:
   expired=S.t[j]>=deadline[act]
   active[act[expired]]=False
   act=act[expired==False];j=j[expired==False]
   if not len(act):break
  b=S.bid[j];a=S.ask[j];L=lim[act]
  cross=np.isfinite(a)&(a<=L+EPS)
  if rule=='cross':f=cross
  elif rule=='strict':f=cross|(np.isfinite(S.low[j])&(S.low[j]<=L+EPS))
  elif rule=='touch':
   f=(np.isfinite(b)&(b<L-EPS))|(np.isfinite(S.low[j])&(S.low[j]<=L+EPS))|(np.isfinite(S.last[j])&(S.last[j]<=L+EPS))|cross
  else:raise ValueError(rule)
  trigger=np.zeros(len(act),bool)
  if drop is not None:
   m=(b+a)/2
   trigger=np.isfinite(m)&(m<=mid0[act]-drop+EPS)
  ambiguous[act[f&trigger]]=True
  if cancel_first:f=f&~trigger
  fi=act[f];filled[fi]=True;ft[fi]=S.t[j[f]];active[fi]=False
  ti=act[(~f)&trigger];active[ti]=False;cancelled[ti]=True
 return dict(valid=valid,filled=filled,limit=lim,fill_t=ft,cancelled=cancelled,ambiguous=ambiguous)

def subset_sim(sim,mask):
 return {k:v[mask] for k,v in sim.items()}

def scope_mask(D,scope):
 if scope=='POOLED':return (D.sport!='NCAAB').to_numpy()
 return (D.sport==scope).to_numpy()

def maker12(D,sim,track,family,label,forward=True,primary=False,kind='strategy',extra=None):
 v=sim['valid']
 D=D.loc[v].reset_index(drop=True)
 sm=subset_sim(sim,v)
 f=sm['filled'];n=len(D)
 h=D.hit.to_numpy(float);m=D.mid_prob.to_numpy(float)
 def avg(x):return float(np.mean(x)) if len(x) else None
 rf=avg(h[f]-m[f]);ru=avg(h[~f]-m[~f])
 fw=avg(f[h==1].astype(float));fl=avg(f[h==0].astype(float))
 F=D.loc[f].reset_index(drop=True)
 out=dict(posted=n,filled=int(f.sum()),fill_rate=float(f.mean()) if n else None,
   cancelled=int(sm['cancelled'].sum()),ambiguous_same_snapshot=int(sm['ambiguous'].sum()),
   adverse_selection_pp=100*(rf-ru) if rf is not None and ru is not None else None,
   residual_filled_pp=100*rf if rf is not None else None,
   winner_loser_fill_ratio=fw/fl if fw is not None and fl not in (None,0) else None)
 ex=dict(posted=n,fill_rate=out['fill_rate'],adverse_selection_pp=out['adverse_selection_pp'],
         winner_loser_fill_ratio=out['winner_loser_fill_ratio'],cancelled=out['cancelled'])
 if extra:ex.update(extra)
 out['maker']=evaluate(F,track,family,label+'|maker_fee',price=sm['limit'][f],fee=.0175,kind=kind,forward=forward,primary=primary,extra=ex)
 out['zero']=evaluate(F,track,family,label+'|zero_fee',price=sm['limit'][f],fee=0.,kind='hypothetical_passive',forward=forward,primary=False,extra=ex)
 out['profit_per_posted']=float(out['maker'].get('profit',0)/n) if n else None
 return out

def steam12(S,window,threshold,delayed=False):
 prepare(S)
 n=len(S.C)
 init=S.initial[S.cid]
 safeinit=np.maximum(init,0)
 mins=(S.tip-S.t)/60
 ok=S.ok&(init>=0)&(S.t>S.t[safeinit])&(S.ask>=.05-EPS)
 if window=='afl11':
  early=ok # replaced below
  eok=S.ok
  ei=first_per_contract(S,np.flatnonzero(eok))
  li=first_per_contract(S,np.flatnonzero(S.ok&(mins<=90)&(mins>0)))
  P=pd.DataFrame({'cid':S.cid[ei],'e':ei}).merge(pd.DataFrame({'cid':S.cid[li],'l':li}),on='cid')
  e=P.e.to_numpy(np.int64);l=P.l.to_numpy(np.int64)
  keep=(S.t[l]>S.t[e])&(S.ask[l]>=.05-EPS)
  e=e[keep];l=l[keep]
  if threshold is not None:
   k=(S.mid[l]-S.mid[e])>=threshold-EPS
   e=e[k];l=l[k]
 else:
  w=float(window)
  ok &= mins>=w-EPS
  if threshold is None:
   # Unconditional baseline: first available quote in the same 180-minute-to-window interval.
   ok &= mins<=180+EPS
  else:
   ok &= (S.mid-S.mid[safeinit])>=threshold-EPS
  l=first_per_contract(S,np.flatnonzero(ok));e=init[l]
 if delayed and len(l):
  # Post at the next valid quote after observing the signal.
  ne=[];nl=[]
  for a,b in zip(e,l):
   j=b+1;end=S.end[S.cid[b]]
   while j<end and not S.ok[j]:j+=1
   if j<end:
    if window!='afl11' and (S.tip[j]-S.t[j])/60<float(window)-EPS:continue
    ne.append(a);nl.append(j)
  e=np.asarray(ne,np.int64);l=np.asarray(nl,np.int64)
 if len(l):
  assert (S.t[e]<S.t[l]).all() and (S.t[l]<S.tip[l]).all()
 return e,l

def track1(s):
 S=seq();prepare(S)
 configs=list(itertools.product(['30','60'],[None,.02,.03,.05],['bid','bid+0.01'],[None,.02,.03]))
 # Interleave to balance work.
 mine=[c for i,c in enumerate(configs) if i%14==s]
 out=[]
 cache={}
 def get(w,th,delayed=False):
  key=(w,th,delayed)
  if key not in cache:
   e,l=steam12(S,w,th,delayed)
   D=frame(S,l)
   D['n_subsequent']=S.remaining[l]
   D['start_t']=S.t[e]
   D['delta']=S.mid[l]-S.mid[e]
   cache[key]=(e,l,D)
  return cache[key]

 for w,th,pl,drop in mine:
  e,l,D=get(w,th)
  sig='unconditional' if th is None else f'up>={th:.2f}'
  guard='none' if drop is None else f'cancel{int(round(drop*100))}c'
  for rule in (['cross','touch'] if pl=='bid' and drop is None else ['cross']):
   sim=sim12(S,l,pl,drop,rule)
   for scope in ['POOLED','NBA','NFL','NHL','NCAAF','NCAAB','MLB']:
    sm=scope_mask(D,scope)
    if not sm.any():continue
    for coverage in ['ge3','all']:
     if coverage=='all' and scope!='POOLED':continue
     mask=sm&D.is_forward.to_numpy(bool)
     if coverage=='ge3':mask &= D.n_subsequent.to_numpy()>=3
     if not mask.any() and scope in ['MLB']:continue
     fam=f'{scope}|{w}m|forward'
     lab=f'{fam}|{sig}|{pl}|{guard}|{rule}|{coverage}'
     kind='strategy' if rule=='cross' else 'hypothetical_passive'
     rec=dict(scope=scope,window=w,signal=sig,placement=pl,guard=guard,rule=rule,coverage=coverage,period='forward',
       result=maker12(D.loc[mask],subset_sim(sim,mask),'T1',fam,lab,primary=(coverage=='ge3' and rule=='cross'),kind=kind,
                      extra=dict(sport_scope=scope,price_type='real_kalshi')))
     out.append(rec)
   if drop is not None and rule=='cross':
    opt=sim12(S,l,pl,drop,rule,cancel_first=True)
    mask=scope_mask(D,'POOLED')&D.is_forward.to_numpy(bool)&(D.n_subsequent.to_numpy()>=3)
    fam=f'POOLED|{w}m|forward'
    lab=f'{fam}|{sig}|{pl}|{guard}|cross|ge3|optimistic_cancel_first'
    out.append(dict(scope='POOLED',window=w,signal=sig,placement=pl,guard=guard,rule='cross',coverage='ge3',
      period='forward',variant='optimistic_cancel_first',
      result=maker12(D.loc[mask],subset_sim(opt,mask),'T1',fam,lab,kind='diagnostic',extra=dict(sport_scope='POOLED',price_type='real_kalshi'))))
  print('done',w,th,pl,drop,flush=True)

 # AFL-11 reproduction and timing/liquidity decomposition.
 audit_tasks=[(th,pl) for th in [.02,.03,.05] for pl in ['bid','bid+0.01']]
 for i,(th,pl) in enumerate(audit_tasks):
  if i!=s:continue
  e,l,D=get('afl11',th)
  sim=sim12(S,l,pl,None,'cross')
  base=scope_mask(D,'POOLED')&D.is_forward.to_numpy(bool)
  mins=D.minutes_to_tip.to_numpy();rep=D.n_subsequent.to_numpy()>=3
  spread=D.spread.to_numpy()
  filters={
   'original':np.ones(len(D),bool),
   'ge3':rep,
   'lt3':~rep,
   'ge30m':mins>=30,
   'ge60m':mins>=60,
   'lt30m':mins<30,
   'ge30m_ge3':(mins>=30)&rep,
   'ge60m_ge3':(mins>=60)&rep,
   'liquid_ge3':(spread<=.020001)&rep,
   'wide_ge3':(spread>.020001)&rep,
   'ask_lt50_ge3':(D.ask.to_numpy()<.5)&rep,
   'ask_ge50_ge3':(D.ask.to_numpy()>=.5)&rep,
   'yes_ge3':(D.side.to_numpy()=='yes')&rep,
   'no_ge3':(D.side.to_numpy()=='no')&rep,
  }
  for name,fm in filters.items():
   mask=base&fm;fam='POOLED|afl11|forward'
   lab=f'{fam}|up>={th:.2f}|{pl}|none|cross|{name}'
   out.append(dict(scope='POOLED',window='afl11',signal=f'up>={th:.2f}',placement=pl,guard='none',rule='cross',
      coverage=name,period='forward',variant='afl11_audit',
      result=maker12(D.loc[mask],subset_sim(sim,mask),'T1',fam,lab,kind='diagnostic' if name!='original' else 'strategy',
       extra=dict(sport_scope='POOLED',price_type='real_kalshi'))))
  for w in ['30','60']:
   e2,l2,D2=get(w,th,True)
   sm2=sim12(S,l2,pl,None,'cross')
   mask=scope_mask(D2,'POOLED')&D2.is_forward.to_numpy(bool)&(D2.n_subsequent.to_numpy()>=3)
   fam=f'POOLED|{w}m|forward';lab=f'{fam}|up>={th:.2f}|{pl}|none|cross|ge3|delayed_one_quote'
   out.append(dict(scope='POOLED',window=w,signal=f'up>={th:.2f}',placement=pl,guard='none',rule='cross',coverage='ge3',
      period='forward',variant='delayed_one_quote',
      result=maker12(D2.loc[mask],subset_sim(sm2,mask),'T1',fam,lab,extra=dict(sport_scope='POOLED',price_type='real_kalshi'))))
  # Taker comparison on the original signal.
  Y=D.loc[base].reset_index(drop=True)
  evaluate(Y,'T1','POOLED|afl11|forward',f'POOLED|afl11|up>={th:.2f}|{pl}|taker_context',price=Y.ask.to_numpy(float),
           fee=.07,kind='diagnostic',extra=dict(sport_scope='POOLED',price_type='real_kalshi'))

 # Record chronological disjointness of warm-up and forward periods.
 C=S.C
 for sp,z in C.groupby('sport'):
  tr=z[~z.is_forward];te=z[z.is_forward]
  if len(tr) and len(te):
   ov=len(set(tr.game_key)&set(te.game_key));assert ov==0
   assert tr.game_date.max()<te.game_date.min()
   FOLDS.append(dict(track='T1',sport=sp,train_max=str(tr.game_date.max()),test_min=str(te.game_date.min()),game_overlap=ov))
 return dict(cells=out)


def epoch12(s):
 x=pd.to_datetime(s,utc=True,errors='coerce',format='mixed')
 return (x-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds().to_numpy(float)

def ticker_line(t,family):
 pp=str(t).split('-')
 if len(pp)<3:return np.nan
 if family=='ML':return 0.
 if family=='Total':
  try:return float(pp[2])-.5
  except:return np.nan
 m=re.match(r'^([A-Z]+?)(\d+(?:\.\d+)?)$',pp[2])
 return float(m.group(2))-.5 if m else np.nan

def sb12(S,dataset):
 C=S.C
 if dataset=='afl11':
  X=data('sportsbook_sequences.parquet').copy()
  # Exact contract identity: sport, game, market, line, and side are encoded by ticker + side.
  K=C[['cid','sport','game_key','game_date','ticker','side','family','tip']].copy()
  X=X.merge(K,on=['sport','game_key','game_date','ticker','side'],how='inner',validate='many_to_one')
  X['sb_t']=epoch12(X.sb_ts)
  X['tip']=np.minimum(X.tip.to_numpy(float),epoch12(X.commence))
  X['market']=X.family
  X['line']=[ticker_line(t,f) for t,f in zip(X.ticker,X.family)]
  X=X[X.line.notna()].copy()
 else:
  X=data('sportsbook_expanded.parquet').copy()
 X=X[(X.sb_t<X.tip)&X.sb_fair.between(0,1)].copy()
 X=X.sort_values(['cid','sb_source','sb_t','n_books'],ascending=[True,True,True,False])
 X=X.drop_duplicates(['cid','sb_source','sb_t'])
 return X.reset_index(drop=True)

def lead_events(S,X,maxlag):
 prepare(S)
 rows=[]
 coverage=collections.Counter()
 for (cid,src),z in X.groupby(['cid','sb_source'],sort=False):
  cid=int(cid)
  if len(z)<2:continue
  coverage['series_with_two_sportsbook_times']+=1
  a,b=int(S.start[cid]),int(S.end[cid])
  q=np.arange(a,b)
  q=q[S.ok[q]]
  if not len(q):continue
  qt=S.t[q]
  st=z.sb_t.to_numpy(float);sv=z.sb_fair.to_numpy(float);nb=z.n_books.to_numpy(float)
  tip=float(z.tip.min())
  for k in range(1,len(z)):
   t0=st[0];t1=st[k]
   if not t0<t1<tip:continue
   p=int(np.searchsorted(qt,t1,side='left'))
   if p>=len(q):continue
   j=int(q[p]);te=float(S.t[j])
   if not (t1<=te<tip):continue
   if te-t1>maxlag*60:continue
   # Do not act on a sportsbook value superseded by a later observation before entry.
   if k+1<len(z) and st[k+1]<=te:continue
   # Kalshi baseline: latest quote no later than the initial sportsbook observation.
   p0=int(np.searchsorted(qt,t0,side='right'))-1
   baseline='at_or_before_sb0'
   if p0<0 or t0-qt[p0]>120*60:
    # Otherwise use the first Kalshi quote after sb0, strictly before sb1.
    p0=int(np.searchsorted(qt,t0,side='left'))
    baseline='between_sb0_sb1'
    if p0>=len(q) or qt[p0]>=t1:
     j0=-1
    else:j0=int(q[p0])
   else:j0=int(q[p0])
   km=float(S.mid[j]-S.mid[j0]) if j0>=0 else np.nan
   # Subsequent pregame Kalshi midpoint is diagnostic closing-line movement only.
   later=q[(qt>te)&(qt<tip)]
   lastmid=float(S.mid[later[-1]]) if len(later) else np.nan
   rows.append((cid,src,t0,t1,j,float(sv[0]),float(sv[k]),float(sv[k]-sv[0]),km,
                float(S.mid[j]),float(sv[k]-S.ask[j]),int(min(nb[0],nb[k])),tip,lastmid,baseline))
 Xr=pd.DataFrame(rows,columns=['cid','sb_source','sb0','sb1','j','fair0','fair1','sb_delta','k_delta','k_mid','dislocation','n_books','deadline','lastmid','baseline'])
 return Xr,dict(coverage)

def track2(s):
 S=seq();prepare(S)
 plan={
 14:('afl11',30,'move'),15:('afl11',30,'dislocation'),
 16:('expanded',30,'move'),17:('expanded',30,'dislocation'),
 18:('afl11',5,'both'),19:('expanded',5,'both'),
 20:('afl11',120,'both'),21:('expanded',120,'both')}
 dataset,lag,which=plan[s]
 X=sb12(S,dataset)
 E,cov=lead_events(S,X,lag)
 cov.update(sportsbook_rows=len(X),matched_contracts=int(X.cid.nunique()),aligned_events=len(E),
            aligned_contracts=int(E.cid.nunique()) if len(E) else 0)
 out=[]
 signals=[]
 if which in ['move','both']:
  for th in [.02,.03,.04]:signals.append((f'sb_up>={th:.2f}|kalshi_move<=0.01','move',th))
 if which in ['dislocation','both']:
  for th in [.02,.03]:signals.append((f'sb_fair-kalshi_ask>={th:.2f}','dislocation',th))
 signals.append(('baseline|all_aligned','baseline',0.))

 for sig,typ,th in signals:
  if len(E):
   if typ=='move':m=(E.sb_delta>=th-EPS)&(E.k_delta<=.01+EPS)
   elif typ=='dislocation':m=E.dislocation>=th-EPS
   else:m=pd.Series(True,index=E.index)
   Z=E[m].copy()
  else:Z=E.copy()
  # Keep sources separate so different consensus compositions do not create artificial moves.
  for src in ['game_snapshots','event_odds']:
   Y=Z[Z.sb_source==src].sort_values(['sb1','j']).copy() if len(Z) else Z.copy()
   if len(Y):Y=Y.drop_duplicates('cid',keep='first')
   idx=Y.j.to_numpy(np.int64) if len(Y) else np.array([],np.int64)
   D=frame(S,idx)
   if len(D):
    assert (Y.sb0.to_numpy()<Y.sb1.to_numpy()).all()
    assert (Y.sb1.to_numpy()<=D.t0.to_numpy()).all()
    assert (D.t0.to_numpy()<Y.deadline.to_numpy()).all()
   D['n_subsequent']=S.remaining[idx]
   for c in ['sb_delta','k_delta','dislocation','n_books','lastmid','deadline']:
    D[c]=Y[c].to_numpy() if len(Y) else np.array([])
   deadline=D.deadline.to_numpy(float)
   sims={pl:sim12(S,idx,pl,None,'cross',deadline=deadline) for pl in ['bid','bid+0.01']}
   for scope in ['POOLED','NBA','NFL','NHL','NCAAF','NCAAB','MLB']:
    if scope=='MLB' and not (D.sport=='MLB').any():continue
    for books in (['consensus2+','all_books'] if lag==30 else ['consensus2+']):
     mask=scope_mask(D,scope)&D.is_forward.to_numpy(bool)
     if books=='consensus2+':mask &= D.n_books.to_numpy(float)>=2
     if scope not in ['POOLED'] and (books!='consensus2+' or lag!=30):continue
     if not mask.any() and scope!='POOLED':continue
     fam=f'{dataset}|{src}|lag{lag}m|{scope}|{books}'
     lab=f'{fam}|{sig}'
     V=D.loc[mask].reset_index(drop=True)
     ex=dict(sport_scope=scope,price_type='real_kalshi')
     rec=dict(dataset=dataset,source=src,maxlag=lag,scope=scope,books=books,signal=sig,n=len(V))
     rec['taker']=evaluate(V,'T2',fam,lab+'|taker',price=V.ask.to_numpy(float),fee=.07,
         primary=(typ!='baseline' and books=='consensus2+'),kind='strategy' if typ!='baseline' else 'diagnostic',extra=ex)
     for pl in ['bid','bid+0.01']:
      rep=mask&(D.n_subsequent.to_numpy()>=3)
      rec[pl]=maker12(D.loc[rep],subset_sim(sims[pl],rep),'T2',fam,lab+f'|maker_{pl}|ge3',
          primary=(typ!='baseline' and books=='consensus2+'),extra=ex)
     if len(V):
      cl=V.lastmid.to_numpy(float)-V.mid_prob.to_numpy(float)
      dg=logdiag('T2',fam,lab+'|subsequent_mid_drift',V,cl,extra=ex)
      rec['subsequent_mid_drift']=dg['effect']
     out.append(rec)
   print('done',dataset,lag,sig,src,flush=True)
 C=S.C
 for sp,z in C[C.cid.isin(set(X.cid))].groupby('sport'):
  tr=z[~z.is_forward];te=z[z.is_forward]
  if len(tr) and len(te):
   ov=len(set(tr.game_key)&set(te.game_key));assert ov==0
   FOLDS.append(dict(track='T2',sport=sp,train_max=str(tr.game_date.max()),test_min=str(te.game_date.min()),game_overlap=ov))
 return dict(cells=out,coverage=cov)


def logit12(p):
 p=np.clip(np.asarray(p,float),1e-4,1-1e-4)
 return np.log(p/(1-p))

def fit_residual(train,test,seed=0):
 fc=[f'x{i}' for i in range(1,7)]
 if len(train)>120000:
  train=train.iloc[np.sort(np.random.default_rng(seed).choice(len(train),120000,replace=False))]
 X=train[fc].to_numpy(float,copy=True);T=test[fc].to_numpy(float,copy=True)
 X[~np.isfinite(X)]=np.nan;T[~np.isfinite(T)]=np.nan
 med=np.zeros(len(fc))
 for j in range(len(fc)):
  v=X[:,j][np.isfinite(X[:,j])]
  if len(v):med[j]=np.median(v)
 X=np.where(np.isfinite(X),X,med);T=np.where(np.isfinite(T),T,med)
 mu=X.mean(0);sd=X.std(0);sd[sd<1e-8]=1
 X=np.clip((X-mu)/sd,-5,5);T=np.clip((T-mu)/sd,-5,5)
 def design(D,Z):
  base=D.fair.to_numpy(float).copy()
  bad=~np.isfinite(base)|(base<=0)|(base>=1)
  base[bad]=D.price.to_numpy(float)[bad]
  off=logit12(base)
  return off,np.column_stack([np.ones(len(D)),off,Z])
 off,A=design(train,X);offt,B=design(test,T)
 y=train.hit.to_numpy(float)
 # Remove pushes from binary fitting.
 keep=np.abs(train.pay.to_numpy(float)-y)<1e-6
 A=A[keep];off=off[keep];y=y[keep]
 lam=.002
 def fun(w):
  z=off+A@w
  loss=np.mean(np.logaddexp(0,z)-y*z)+lam*np.sum(w*w)/2
  pr=1/(1+np.exp(-np.clip(z,-40,40)))
  return loss,A.T@(pr-y)/len(y)+lam*w
 res=optimize.minimize(fun,np.zeros(A.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':100})
 return 1/(1+np.exp(-np.clip(offt+B@res.x,-40,40)))

def track3(s):
 if s==29:return track3_unpriced()
 sports={22:['NBA'],23:['NBA'],24:['NBA'],25:['NFL'],26:['NHL'],27:['NCAAF','NCAAB'],28:['MLB']}[s]
 H=pd.read_parquet(find('historical.parquet'),filters=[('sport','in',sports),('game_date','<=',MAXD)])
 assert (H.game_date.astype(str)>='2026-12-27').sum()==0
 if s==22:H=H[(H.dataset.astype(str)=='fs_legs')&(H.price_type.astype(str)=='real_sportsbook')]
 elif s==23:H=H[(H.dataset.astype(str)=='fs_legs')&(H.price_type.astype(str)!='real_sportsbook')]
 elif s==24:H=H[H.dataset.astype(str)!='fs_legs']
 H=H.copy()
 for c in ['sport','season','dataset','market','price_type','price_source','side']:
  H[c]=H[c].astype(str)
 H['game_date']=H.game_date.astype(str);H['game_key']=H.game_key.astype(str)
 def owner(sp,ds,pt):
  if sp=='NBA':
   if ds=='fs_legs':return 22 if pt=='real_sportsbook' else 23
   return 24
  if sp=='NFL':return 25
  if sp=='NHL':return 26
  if sp in ['NCAAF','NCAAB']:return 27
  if sp=='MLB':return 28
  raise ValueError(sp)
 out=[];coverage=[]
 groups=list(H.groupby(['sport','dataset','price_type','market'],sort=True,observed=True).groups.keys())
 for sp,ds,pt,mk in groups:
  if owner(sp,ds,pt)!=s:continue
  D=H[(H.sport==sp)&(H.dataset==ds)&(H.price_type==pt)&(H.market==mk)].copy()
  D=D.sort_values(['game_date','game_key'],kind='stable').reset_index(drop=True)
  assert (D.groupby('game_key').game_date.nunique()==1).all()
  dates=np.array(sorted(D.game_date.unique()))
  seasons=list(D.groupby('season').game_date.min().sort_values().index)
  fam=f'{sp}|{ds}|{pt}|{mk}'
  cov=dict(sport=sp,dataset=ds,price_type=pt,market=mk,rows=len(D),games=int(D.game_key.nunique()),
           seasons=seasons,min_date=str(dates[0]),max_date=str(dates[-1]),
           price_sources=sorted(D.price_source.unique().tolist()))
  coverage.append(cov)
  if len(dates)<4 or len(D)<100:
   cov['skipped']='insufficient chronological data';continue

  # Full-season expanding folds when multiple seasons are available.
  season_counts=D.groupby('season').size()
  usable=[z for z in seasons if season_counts[z]>=max(100,.02*len(D))]
  folds=[]
  if len(usable)>=2:
   starts=[]
   for z in usable[1:]:
    starts.append(str(D.loc[D.season==z,'game_date'].min()))
   starts=sorted(set(starts))
   for i,a in enumerate(starts):
    b=starts[i+1] if i+1<len(starts) else '9999-12-31'
    folds.append((a,b,'season'))
  else:
   cuts=[dates[int(len(dates)*q)] for q in [.25,.4375,.625,.8125]]
   cuts=sorted(set(cuts))
   for i,a in enumerate(cuts):
    b=cuts[i+1] if i+1<len(cuts) else '9999-12-31'
    folds.append((a,b,'chronological_block'))

  pred=np.full(len(D),np.nan);foldid=np.full(len(D),-1,int)
  seen=set()
  for fi,(a,b,typ) in enumerate(folds):
   tr=(D.game_date<a).to_numpy()
   te=((D.game_date>=a)&(D.game_date<b)).to_numpy()
   if tr.sum()<50 or te.sum()==0:continue
   train=D.loc[tr];test=D.loc[te]
   tg=set(train.game_key);eg=set(test.game_key)
   assert not(tg&eg) and not(seen&eg)
   assert train.game_date.max()<test.game_date.min()
   seen|=eg
   pred[te]=fit_residual(train,test,seed=fi)
   foldid[te]=fi
   FOLDS.append(dict(track='T3',sport=sp,dataset=ds,price_type=pt,market=mk,fold=fi,type=typ,
      train_max=str(train.game_date.max()),test_min=str(test.game_date.min()),test_max=str(test.game_date.max()),
      train_rows=int(tr.sum()),test_rows=int(te.sum()),game_overlap=0))
  O=D.loc[np.isfinite(pred)].copy().reset_index(drop=True)
  O['pred']=pred[np.isfinite(pred)]
  cov['oos_rows']=len(O)
  if not len(O):continue
  fee=.07 if pt=='kalshi' else 0.
  real=pt=='real_sportsbook'
  ex=dict(sport_scope=sp,price_type=pt,dataset=ds,market=mk)

  def ev(Z,label,primary=False,kind='strategy'):
   Z=Z.reset_index(drop=True)
   p=Z.price.to_numpy(float);pay=Z.pay.to_numpy(float)
   ss={}
   for se,Q in Z.groupby('season',sort=True):
    c=Q.price.to_numpy(float);c=c+fee*c*(1-c)
    ss[str(se)]=dict(n=len(Q),games=int(Q.game_key.nunique()),roi=ratio(Q.pay.to_numpy(float),c))
   substantial=[v for v in ss.values() if v['games']>=10 and v['roi'] is not None]
   extra=dict(ex,seasons=len(ss),positive_seasons=sum(v['roi']>0 for v in substantial),
              evaluated_seasons=len(substantial))
   r=evaluate(Z,'T3',fam,fam+'|'+label,price=p,pay=pay,fee=fee,kind=kind if real else ('diagnostic' if kind=='diagnostic' else 'nonprimary_price'),
              primary=primary and real,extra=extra)
   r['by_season']=ss
   out.append(dict(sport=sp,dataset=ds,price_type=pt,market=mk,rule=label,result=r))
   return r

  ev(O,'baseline_all',kind='diagnostic')
  edge=O.pred.to_numpy(float)-O.price.to_numpy(float)
  for th in [.02,.04,.06]:
   Z=O.loc[edge>th].copy()
   ev(Z,f'wf_edge>{th:.2f}',primary=True)
   # One selection per game and side-independent market: highest predicted edge is not needed;
   # choose the first eligible row using only pregame ordering.
   if len(Z):
    Z=Z.assign(_edge=Z.pred-Z.price).sort_values(['game_date','game_key','_edge'],ascending=[True,True,False],kind='stable')
    ev(Z.drop_duplicates('game_key'),f'wf_edge>{th:.2f}|one_per_game',primary=True)
  if O.model_p.notna().sum()>=50:
   me=O.model_p.to_numpy(float)-O.price.to_numpy(float)
   for th in [.02,.04,.06]:
    ev(O.loc[me>th],f'stored_model_edge>{th:.2f}',primary=True)
  y=O.hit.to_numpy(float)
  base=O.fair.to_numpy(float).copy()
  bad=~np.isfinite(base)|(base<=0)|(base>=1);base[bad]=O.price.to_numpy(float)[bad]
  diff=(O.pred.to_numpy(float)-y)**2-(base-y)**2
  logdiag('T3',fam,fam+'|brier_model_minus_market',O,diff,extra=ex)
  cov.update(brier_model=float(np.mean((O.pred.to_numpy(float)-y)**2)),brier_market=float(np.mean((base-y)**2)))
  print('done',fam,len(D),len(O),flush=True)
 return dict(cells=out,coverage=coverage)

def track3_unpriced():
 W=data('historical_wf_unpriced.parquet')
 out=[]
 for (sp,ds,mk),D in W.groupby(['sport','dataset','market'],sort=True):
  D=D.reset_index(drop=True)
  y=D.hit.to_numpy(float)
  b0=(D.p0.to_numpy(float)-y)**2;b1=(D.p1.to_numpy(float)-y)**2
  fam=f'{sp}|{ds}|unpriced|{mk}'
  ex=dict(sport_scope=sp,price_type='unpriced',dataset=ds,market=str(mk))
  dg=logdiag('T3',fam,fam+'|brier_model_minus_base',D,b1-b0,extra=ex)
  rec=dict(sport=sp,dataset=ds,market=str(mk),n=len(D),games=int(D.game_key.nunique()),
    min_date=str(D.game_date.min()),max_date=str(D.game_date.max()),brier_base=float(b0.mean()),
    brier_model=float(b1.mean()),brier_diff=dg['effect'],t_game=dg['t_game'],t_date=dg['t_date'],buckets={})
  for th in [.02,.04,.06]:
   m=(D.p1-D.p0).to_numpy()>th
   Z=D.loc[m].reset_index(drop=True)
   q=logdiag('T3',fam,fam+f'|model_minus_base>{th:.2f}|hit_minus_base',Z,
      Z.hit.to_numpy(float)-Z.p0.to_numpy(float),extra=ex)
   rec['buckets'][str(th)]=dict(n=len(Z),hit_minus_base=q['effect'],t_game=q['t_game'],t_date=q['t_date'])
  out.append(rec)
 return dict(unpriced=out)


def dab_pay():
 return json.load(open(find('dabble_payouts.json')))

def break_even(mode,k,factor=1.):
 P=dab_pay()
 if mode=='all_in':
  if str(k) not in P['all_in']:return None
  tab={0:float(P['all_in'][str(k)])}
 else:
  if str(k) not in P['hedge']:return None
  tab={int(a):float(b) for a,b in P['hedge'][str(k)].items()}
 def ev(p):
  return factor*sum(v*stats.binom.pmf(m,k,1-p) for m,v in tab.items())-1
 if ev(1)<0:return None
 return float(optimize.brentq(ev,1e-9,1.))

def desc12(x):
 x=pd.to_numeric(pd.Series(x),errors='coerce').replace([np.inf,-np.inf],np.nan).dropna().to_numpy(float)
 if not len(x):return dict(n=0)
 return dict(n=int(len(x)),mean=float(x.mean()),median=float(np.median(x)),min=float(x.min()),
   p25=float(np.quantile(x,.25)),p75=float(np.quantile(x,.75)),max=float(x.max()))

def dab_hair(D,mode,k,col='displayed'):
 Z=D[D[col].notna()&(D[col]>0)&D.standard.notna()&(D.standard>0)].copy()
 r=Z[col]/Z.standard
 out=dict(mode=mode,k=int(k) if k is not None else None,ratio=desc12(r))
 if len(Z):
  med=float(np.median(r))
  out.update(median_haircut=1-med,mean_haircut=1-float(r.mean()),
    displayed=desc12(Z[col]),standard=sorted(map(float,Z.standard.unique())))
  if k is not None and mode in ['all_in','hedge']:
   out.update(standard_break_even=break_even(mode,int(k)),adjusted_break_even=break_even(mode,int(k),med))
 return out

def dab_roi(D,label,stake,pay,primary=False):
 D=D.reset_index(drop=True).copy()
 stake=np.asarray(stake,float);pay=np.asarray(pay,float)
 ok=np.isfinite(stake)&np.isfinite(pay)&(stake>0)
 D=D.loc[ok].reset_index(drop=True);stake=stake[ok];pay=pay[ok]
 # Dabble tickets are retrospective accounting; never promote them as forward strategies.
 r=evaluate(D,'T4','Dabble',label,price=stake,pay=pay,kind='diagnostic',forward=False,primary=False,
   extra=dict(sport_scope='DABBLE',price_type='dabble'))
 r.update(stake=float(stake.sum()),returned=float(pay.sum()),net=float(pay.sum()-stake.sum()))
 return r

def track4(s):
 P=dab_pay()
 A=data('dabble_actual.parquet').copy()
 S=data('dabble_slips.parquet').copy()
 if s==30:
  out=dict(entries=len(A),settlement_counts=A.settlement.value_counts().to_dict(),haircuts=[],roi=[])
  for (mode,k),D in A.groupby(['mode','k']):
   out['haircuts'].append(dab_hair(D,mode,k))
  Z=A[A.payout.notna()&A.stake.notna()&(A.stake>0)].copy()
  out['roi'].append(dict(group='all_settled',result=dab_roi(Z,'actual|all_settled',Z.stake,Z.payout)))
  for (mode,k),D in Z.groupby(['mode','k']):
   out['roi'].append(dict(group=f'{mode}|{k}',result=dab_roi(D,f'actual|{mode}|{k}',D.stake,D.payout)))
  for st,D in Z.groupby('settlement'):
   out['roi'].append(dict(group='settlement|'+st,result=dab_roi(D,'actual|settlement|'+st,D.stake,D.payout)))
  std=[]
  for r in Z.itertuples():
   if r.mode=='hedge' and pd.notna(r.misses):
    std.append(float(P['hedge'].get(str(int(r.k)),{}).get(str(int(r.misses)),0.))*r.stake)
   elif r.mode=='all_in' and pd.notna(r.misses):
    std.append(float(P['all_in'].get(str(int(r.k)),0.))*r.stake if r.misses==0 else 0.)
   else:std.append(np.nan)
  out['roi'].append(dict(group='all_settled_standard_counterfactual',result=dab_roi(Z,'actual|standard_counterfactual',Z.stake,std)))
  out['unsettled']=A.loc[A.payout.isna(),['entry_id','game_date','sports','mode','k','displayed','stake']].to_dict('records')
  return out

 if s==31:
  out=dict(slips=len(S),haircuts=[],roi=[],coverage={})
  S['cohort']=np.where(S.placement.isin(['real','reported_real']),'real_or_reported','paper_or_unknown')
  out['coverage']=dict(graded=int(S.graded.sum()),excluded=int(S.excluded.sum()),
    displayed=int(S.displayed.notna().sum()),leg_product=int(S.leg_product.notna().sum()),
    modes=S['mode'].value_counts().to_dict())
  for (mode,k),D in S.groupby(['mode','k']):
   for col in ['displayed','leg_product']:
    h=dab_hair(D,mode,k,col);h['measure']=col
    if h['ratio']['n']:out['haircuts'].append(h)
  Z=S[S.graded&~S.excluded].copy()
  def sizeband(r):
   k=int(r.k)
   if r['mode']=='all_in':return 'all_in_2-6' if 2<=k<=6 else 'all_in_other'
   if r['mode']=='hedge':
    if 3<=k<=6:return 'hedge_3-6'
    if 7<=k<=12:return 'hedge_7-12'
    if 13<=k<=16:return 'hedge_13-16'
   return str(r['mode'])+'_other'
  Z['band']=Z.apply(sizeband,axis=1) if len(Z) else []
  for cohort in ['all','real_or_reported','paper_or_unknown']:
   C=Z if cohort=='all' else Z[Z.cohort==cohort]
   for band,D in C.groupby('band'):
    for col in ['standard_return','adjusted_return']:
     out['roi'].append(dict(cohort=cohort,band=band,pricing=col,
       result=dab_roi(D,f'saved|{cohort}|{band}|{col}',np.ones(len(D)),D[col].to_numpy(float))))
    Q=D[D.adjusted_return.notna()]
    out['roi'].append(dict(cohort=cohort,band=band,pricing='standard_on_adjusted_subset',
       result=dab_roi(Q,f'saved|{cohort}|{band}|standard_on_adjusted_subset',np.ones(len(Q)),Q.standard_return.to_numpy(float))))
  # Counterfactual All-In settlement for every graded saved slip of 2-6 legs.
  Q=Z[Z.k.between(2,6)].copy()
  if len(Q):
   vals=[float(P['all_in'][str(int(r.active_k))]) if r.misses==0 and str(int(r.active_k)) in P['all_in'] else 0. for r in Q.itertuples()]
   out['roi'].append(dict(cohort='all',band='counterfactual_all_in_2-6',pricing='standard_return',
      result=dab_roi(Q,'saved|counterfactual_all_in_2-6|standard',np.ones(len(Q)),vals)))
  return out

 if s==32:
  L=data('dabble_legs.parquet').copy()
  out=[]
  for (origin,kind),D in L.groupby(['origin','multiplier_kind']):
   for sp in ['ALL']+sorted(D.sport.unique()):
    Z=D if sp=='ALL' else D[D.sport==sp]
    M=Z[Z.multiplier.notna()&(Z.multiplier>0)]
    rec=dict(origin=origin,kind=kind,sport=sp,rows=len(Z),multiplier=desc12(M.multiplier),
      probability=desc12(Z.probability),graded=int(Z.hit.notna().sum()))
    if len(M):
     rec['fraction_below_one']=float((M.multiplier<1).mean())
     rec['fraction_above_one']=float((M.multiplier>1).mean())
     rec['median_haircut_vs_standard_leg']=1-float(M.multiplier.median())
    G=Z[Z.hit.isin([0,1])].reset_index(drop=True)
    if len(G):
     rec['hit_rate']=float(G.hit.mean())
     GP=G[G.probability.notna()].reset_index(drop=True)
     if len(GP):
      dg=logdiag('T4','Dabble legs',f'legs|{origin}|{kind}|{sp}|hit_minus_probability',GP,
        GP.hit.to_numpy(float)-GP.probability.to_numpy(float),forward=False)
      rec['hit_minus_probability']=dg['effect']
    if len(M):
     logdiag('T4','Dabble legs',f'legs|{origin}|{kind}|{sp}|multiplier_minus_one',M.reset_index(drop=True),
       M.multiplier.to_numpy(float)-1,forward=False)
    out.append(rec)
  return dict(legs=out)

 if s==33:
  out=[]
  L=data('dabble_legs.parquet')
  actual=A[A.displayed.notna()&A.standard.notna()].copy()
  actual['ratio']=actual.displayed/actual.standard
  legs=L[L.multiplier_kind.isin(['displayed','logged'])&L.multiplier.notna()&(L.multiplier>0)]
  legmed=float(legs.multiplier.median()) if len(legs) else np.nan
  for mode in ['all_in','hedge']:
   for ks,tab in P[mode].items():
    k=int(ks)
    standard=float(tab) if mode=='all_in' else float(tab['0'])
    rec=dict(mode=mode,k=k,standard=standard,standard_break_even=break_even(mode,k))
    Z=actual[(actual['mode']==mode)&(actual.k==k)]
    if len(Z):
     f=float(Z.ratio.median())
     rec.update(actual_n=len(Z),actual_median_ratio=f,actual_adjusted_break_even=break_even(mode,k,f))
    rec['scenarios']={str(f):break_even(mode,k,f) for f in [.9,.75,.5,.25,.1,.05,.03]}
    if np.isfinite(legmed):
     rec['illustrative_median_leg_product']=float(legmed**k)
     rec['illustrative_leg_break_even']=break_even(mode,k,float(legmed**k))
    out.append(rec)
  return dict(break_even=out,observed_leg_median=legmed,observed_leg_rows=len(legs))

 if s==34:
  M=data('dabble_matched.parquet').copy()
  out=[]
  for timing,D in M.groupby('match_timing'):
   for sp in ['ALL']+sorted(D.sport.unique()):
    Z=D if sp=='ALL' else D[D.sport==sp]
    Z=Z.reset_index(drop=True)
    rec=dict(timing=timing,sport=sp,n=len(Z),hit_rate=float(Z.hit.mean()) if len(Z) else None,
      mean_kalshi_mid=float(Z.mid_prob.mean()) if len(Z) else None,
      multiplier=desc12(Z.dabble_leg_multiplier))
    dg=logdiag('T4','Dabble matched',f'matched|{timing}|{sp}|hit_minus_kalshi_mid',Z,
       Z.hit.to_numpy(float)-Z.mid_prob.to_numpy(float),forward=False)
    rec['hit_minus_mid']=dg['effect']
    out.append(rec)
  return dict(matched=out)

 if s==35:
  I=pd.read_csv(find('dabble_inventory.csv'))
  meta=json.load(open(find('dabble_meta.json')))
  out=dict(inventory_files=len(I),inventory_status=I.status.value_counts().to_dict(),meta=meta)
  L=data('dabble_legs.parquet')
  # Deduplicate repeated leg observations across sources for a sensitivity check.
  M=L[L.multiplier.notna()&(L.multiplier>0)].copy()
  M=M.drop_duplicates(['game_date','sport','player','market','side','line','multiplier_kind'])
  out['deduplicated_legs']=[]
  for (kind,sp),D in M.groupby(['multiplier_kind','sport']):
   D=D.reset_index(drop=True)
   logdiag('T4','Dabble legs',f'dedup_legs|{kind}|{sp}|multiplier_minus_one',D,D.multiplier.to_numpy(float)-1,forward=False)
   out['deduplicated_legs'].append(dict(kind=kind,sport=sp,multiplier=desc12(D.multiplier)))
  out['tags']=[]
  for (kind,tag),D in L[L.multiplier.notna()].groupby(['multiplier_kind','tag']):
   out['tags'].append(dict(kind=kind,tag=tag,multiplier=desc12(D.multiplier)))
  return out
 raise ValueError(s)


def main():
 global SHARD
 ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=None);a=ap.parse_args()
 SHARD=a.shard if a.shard is not None else int(os.environ.get('AGENT37_SHARD_INDEX','0'))
 start=time.time()
 OUT.mkdir(parents=True,exist_ok=True)
 v=verify_inputs()
 if 0<=SHARD<=13:res=track1(SHARD)
 elif 14<=SHARD<=21:res=track2(SHARD)
 elif 22<=SHARD<=29:res=track3(SHARD)
 elif 30<=SHARD<=35:res=track4(SHARD)
 else:raise ValueError(SHARD)
 keys=[(r['track'],r['family'],r['hypothesis']) for r in LEDGER]
 assert len(keys)==len(set(keys)),[k for k,c in collections.Counter(keys).items() if c>1][:10]
 save('result.json',dict(version='AFL-12',shard=SHARD,runtime_seconds=time.time()-start,
   verification=v,folds=FOLDS,results=res,ledger=LEDGER))
 print('finished shard',SHARD,'tests',len(LEDGER),'seconds',round(time.time()-start,1),flush=True)

if __name__=='__main__':main()
