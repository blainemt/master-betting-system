#!/usr/bin/env python3
"""AFL-13 research/paper only. Hard cutoff 2026-12-26."""
import sys,argparse,json,math,os,time,warnings,itertools,collections,hashlib
import re,shutil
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
 row=dict(version='AFL-13',track=track,shard=SHARD,family=family,hypothesis=hyp,kind='diagnostic',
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
 base=dict(version='AFL-13',track=track,shard=SHARD,family=family,hypothesis=hyp,kind=kind,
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

def epoch12(s):
 x=pd.to_datetime(s,utc=True,errors='coerce',format='mixed')
 return (x-pd.Timestamp('1970-01-01',utc=True)).dt.total_seconds().to_numpy(float)

SRC={0:'college_pregame_candles',1:'ess001_trades',2:'nfl_pregame_candles',3:'nightly_game_lines',4:'quote_time_log',5:'xres037_panel_settled'}
def iso(t):
 if t is None or not np.isfinite(t):return None
 return pd.to_datetime(float(t),unit='s',utc=True).isoformat()

def canonical_seq(buffer=0):
 S=Seq()
 K=data('canonical_tipoff_utc.parquet').set_index('game_key')
 ct=S.C.game_key.map(K.canonical_tip).to_numpy(float)
 assert np.isfinite(ct).all()
 ct=np.minimum(ct,S.C.tip.to_numpy(float))-buffer
 keep=S.t<ct[S.cid]
 removed=int((~keep).sum())
 for name in ['cid','t','bid','ask','low','last','src','mid']:
  setattr(S,name,getattr(S,name)[keep])
 S.C=S.C.copy();S.C['tip']=ct
 S.tip=ct[S.cid]
 n=len(S.C)
 S.start=np.searchsorted(S.cid,np.arange(n),side='left')
 S.end=np.searchsorted(S.cid,np.arange(n),side='right')
 assert (S.t<S.tip).all()
 prepare(S)
 return S,removed

def signal_data(S,w,th,delayed=False):
 e,l=steam12(S,w,th,delayed)
 D=frame(S,l)
 D['n_subsequent']=S.remaining[l]
 D['start_t']=S.t[e]
 D['delta']=S.mid[l]-S.mid[e]
 D['post_src']=[SRC.get(int(x),str(x)) for x in S.src[l]]
 D['initial_src']=[SRC.get(int(x),str(x)) for x in S.src[e]]
 return D

def simple_roi(D):
 if not len(D):return dict(n=0,games=0,dates=0,roi=None)
 p=D['limit'].to_numpy(float);c=p+.0175*p*(1-p)
 return dict(n=int(len(D)),games=int(D.game_key.nunique()),dates=int(D.game_date.nunique()),
   wins=int((D.hit==1).sum()),roi=ratio(D.hit.to_numpy(float),c),profit=float((D.hit-c).sum()))

def track1(s):
 K=data('canonical_tipoff_utc.parquet')
 KI=K.set_index('game_key')
 ex=dict(sport_scope='POOLED',price_type='real_kalshi')
 if s==0:
  S=seq();prepare(S)
  D=signal_data(S,'afl11',.02)
  sim=sim12(S,D.event_idx.to_numpy(np.int64),'bid',None,'cross')
  base=scope_mask(D,'POOLED')&D.is_forward.to_numpy(bool)
  ge=base&(D.n_subsequent.to_numpy()>=3)
  D['limit']=sim['limit'];D['fill_t']=sim['fill_t']
  filled=sim['valid']&sim['filled']
  F=D.loc[ge&filled].copy().reset_index(drop=True)
  assert len(F)==113 and F.game_key.nunique()==29 and F.game_date.nunique()==6,(len(F),F.game_key.nunique(),F.game_date.nunique())
  O=data('tipoff_sources.parquet')
  og={k:d for k,d in O.groupby('game_key')}
  for c in ['canonical_tip','independent_tip','sportsbook_tip','consensus_tip','latest_recorded_tip','spread_minutes','conflict','n_independent_sources']:
   F[c]=F.game_key.map(KI[c])
  F['post_utc']=F.t0.map(iso);F['fill_utc']=F.fill_t.map(iso)
  F['canonical_utc']=F.canonical_tip.map(iso)
  F['afl12_tip_utc']=F.tip.map(iso)
  F['canonical_post_minutes']=(F.canonical_tip-F.t0)/60
  F['canonical_fill_minutes']=(F.canonical_tip-F.fill_t)/60
  F['post_after_canonical']=F.t0>=F.canonical_tip
  F['fill_after_canonical']=F.fill_t>=F.canonical_tip
  F['post_after_independent']=F.t0>=F.independent_tip
  F['fill_after_independent']=F.fill_t>=F.independent_tip
  fill_sources=[];last_mid=[];pre_counts=[];after_counts=[];path=[]
  for r in F.itertuples():
   i=int(r.event_idx);end=int(S.end[int(r.cid)])
   jj=np.arange(i+1,end)
   hit=jj[np.isclose(S.t[jj],r.fill_t)]
   j=int(hit[0]) if len(hit) else i
   fill_sources.append(SRC.get(int(S.src[j]),str(S.src[j])))
   pre=jj[S.t[jj]<r.canonical_tip]
   last_mid.append(float(S.mid[pre[-1]]) if len(pre) else float(S.mid[i]))
   pre_counts.append(int(np.sum(S.ok[pre])) if len(pre) else 0)
   after_counts.append(int(len(jj)-len(pre)))
   path.append(json.dumps([dict(t=iso(S.t[q]),bid=round(float(S.bid[q]),4) if np.isfinite(S.bid[q]) else None,
       ask=round(float(S.ask[q]),4) if np.isfinite(S.ask[q]) else None,src=SRC.get(int(S.src[q]),str(S.src[q])))
       for q in np.arange(int(S.start[int(r.cid)]),end)]))
  F['fill_src']=fill_sources;F['last_pregame_mid']=last_mid
  F['canonical_subsequent']=pre_counts;F['removed_subsequent']=after_counts
  F['quote_path']=path
  cols=['cid','ticker','side','sport','game_key','game_date','family','hit','initial_src','post_src','fill_src','start_t','t0','fill_t',
        'post_utc','fill_utc','afl12_tip_utc','canonical_utc','canonical_tip','independent_tip','sportsbook_tip','consensus_tip',
        'latest_recorded_tip','spread_minutes','conflict','n_independent_sources','canonical_post_minutes','canonical_fill_minutes',
        'post_after_canonical','fill_after_canonical','post_after_independent','fill_after_independent','bid','ask','limit','delta',
        'n_subsequent','canonical_subsequent','removed_subsequent','last_pregame_mid','quote_path']
  F=F[cols].copy()
  F.to_parquet(OUT/'ge3_forensic_fills.parquet',index=False,compression='zstd')
  games=[]
  for gk,d in F.groupby('game_key',sort=True):
   k=KI.loc[gk];src=og[gk]
   times={name:sorted(set(iso(v) for v in z.start)) for name,z in src.groupby('source')}
   games.append(dict(game_key=gk,sport=str(d.sport.iloc[0]),game_date=str(d.game_date.iloc[0]),
      **simple_roi(d),afl12_tip_utc=iso(k.afl12_tip),canonical_tip_utc=iso(k.canonical_tip),
      independent_tip_utc=iso(k.independent_tip),spread_minutes=float(k.spread_minutes),
      conflicting_sources=bool(k.conflict),post_after_canonical=int(d.post_after_canonical.sum()),
      fill_after_canonical=int(d.fill_after_canonical.sum()),
      min_fill_minutes_before=float(d.canonical_fill_minutes.min()),
      median_fill_minutes_before=float(d.canonical_fill_minutes.median()),source_times=times))
  pd.DataFrame([{k:(json.dumps(v) if isinstance(v,dict) else v) for k,v in g.items()} for g in games]).to_parquet(OUT/'ge3_forensic_games.parquet',index=False)

  evaluate(F,'T1','forensic','forensic|original_ge3',price=F['limit'],fee=.0175,kind='diagnostic',extra=ex)
  groups={}
  masks={
   'canonical_pregame':~F.post_after_canonical.astype(bool)&~F.fill_after_canonical.astype(bool),
   'canonical_poststart':F.post_after_canonical.astype(bool)|F.fill_after_canonical.astype(bool),
   'independent_confirmed_pregame':F.independent_tip.notna()&~F.post_after_independent.astype(bool)&~F.fill_after_independent.astype(bool)&~F.fill_after_canonical.astype(bool),
   'no_independent_start':F.independent_tip.isna(),
   'conflicting_start_times':F.conflict.astype(bool),
   'agreeing_start_times':~F.conflict.astype(bool),
   'fill_within_5m':F.canonical_fill_minutes.between(0,5,inclusive='right'),
   'fill_5_to_15m':(F.canonical_fill_minutes>5)&(F.canonical_fill_minutes<=15),
   'fill_15_to_30m':(F.canonical_fill_minutes>15)&(F.canonical_fill_minutes<=30),
   'fill_over_30m':F.canonical_fill_minutes>30,
  }
  for name,m in masks.items():
   Z=F.loc[m].reset_index(drop=True)
   groups[name]=evaluate(Z,'T1','forensic','forensic|'+name,price=Z['limit'],fee=.0175,kind='diagnostic',extra=ex)
  breakdown={}
  for c in ['sport','game_date','family','initial_src','post_src','fill_src']:
   breakdown[c]={str(k):simple_roi(d) for k,d in F.groupby(c)}
  # Compare source coverage of all original fills, including the losing lt3 group.
  A=D.loc[base&filled].copy()
  A['coverage']=np.where(A.n_subsequent>=3,'ge3','lt3')
  coverage={}
  for (cv,src),d in A.groupby(['coverage','post_src']):
   coverage[f'{cv}|{src}']=simple_roi(d)
  # One contract per game and per ticker: reduce dependence on repeated contracts.
  one=F.sort_values(['t0','cid']).drop_duplicates('game_key').reset_index(drop=True)
  groups['first_fill_per_game']=evaluate(one,'T1','forensic','forensic|first_fill_per_game',price=one['limit'],fee=.0175,kind='diagnostic',extra=ex)
  tk=F.sort_values(['t0','cid']).drop_duplicates('ticker').reset_index(drop=True)
  groups['first_fill_per_ticker']=evaluate(tk,'T1','forensic','forensic|first_fill_per_ticker',price=tk['limit'],fee=.0175,kind='diagnostic',extra=ex)

  # Timezone sensitivity: diagnostic only; canonical times themselves are never shifted.
  tz={}
  for hours in [-8,-5,-4,-3,-1,1,3,4,5,8]:
   shifted=F.canonical_tip+hours*3600
   tz[str(hours)]=dict(fills_at_or_after_shifted=int((F.fill_t>=shifted).sum()),posts_at_or_after_shifted=int((F.t0>=shifted).sum()))
  leak=int((F.post_after_canonical|F.fill_after_canonical).sum())
  confirmed=int(masks['independent_confirmed_pregame'].sum())
  if leak==0 and confirmed==len(F):
   verdict='genuine_pregame_timing'
  elif leak==len(F):
   verdict='post_tipoff_leakage'
  elif leak>0:
   verdict='mixed_pregame_and_post_tipoff'
  else:
   verdict='pregame_on_available_times_with_partial_independent_coverage'
  return dict(forensic=dict(verdict=verdict,fills=len(F),games=int(F.game_key.nunique()),dates=sorted(F.game_date.unique().tolist()),
    original=simple_roi(F),leaked_fills=leak,independent_confirmed_fills=confirmed,
    conflicting_fills=int(F.conflict.sum()),groups=groups,breakdown=breakdown,source_coverage=coverage,
    timezone_sensitivity=tz,game_details=games,
    timing=dict(median_post_minutes=float(F.canonical_post_minutes.median()),median_fill_minutes=float(F.canonical_fill_minutes.median()),
      min_fill_minutes=float(F.canonical_fill_minutes.min()),median_limit=float(F['limit'].median()),
      median_delta=float(F.delta.median()),mean_last_pregame_mid=float(F.last_pregame_mid.mean()),hit_rate=float(F.hit.mean()))),
    canonical=json.load(open(find('timing_staging.json'))))

 # Shards 1-8: canonical reruns.
 configs={
  1:[('30',.02,'bid',None,False,0),('30',.03,'bid',None,False,0),('30',.05,'bid',None,False,0)],
  2:[('60',.02,'bid',None,False,0),('60',.03,'bid',None,False,0),('60',.05,'bid',None,False,0)],
  3:[('30',.02,'bid',.02,False,0),('30',.03,'bid',.02,False,0),('30',.05,'bid',.02,False,0)],
  4:[('60',.02,'bid',.02,False,0),('60',.03,'bid',.02,False,0),('60',.05,'bid',.02,False,0)],
  5:[('30',.02,'bid+0.01',None,False,0),('60',.02,'bid+0.01',None,False,0),('30',.05,'bid',.03,False,0),('60',.05,'bid',.03,False,0)],
  6:[('30',.02,'bid',None,True,0),('60',.02,'bid',None,True,0),('30',.05,'bid',None,True,0),('60',.05,'bid',None,True,0)],
  7:[('afl11',.02,'bid',None,False,0),('afl11',.03,'bid',None,False,0),('afl11',.05,'bid',None,False,0)],
  8:[('30',.02,'bid',None,False,300),('60',.02,'bid',None,False,300),('afl11',.02,'bid',None,False,300),('30',None,'bid',None,False,0)]
 }[s]
 out=[];seqs={}
 for w,th,pl,drop,delayed,buf in configs:
  if buf not in seqs:seqs[buf]=canonical_seq(buf)
  S,removed=seqs[buf]
  D=signal_data(S,w,th,delayed)
  sim=sim12(S,D.event_idx.to_numpy(np.int64),pl,drop,'cross')
  f=sim['filled']
  assert (D.loc[f,'t0'].to_numpy()<D.loc[f,'tip'].to_numpy()).all()
  assert (sim['fill_t'][f]<D.loc[f,'tip'].to_numpy()).all()
  sig='unconditional' if th is None else f'up>={th:.2f}'
  guard='none' if drop is None else f'cancel{int(round(drop*100))}c'
  window=w if w=='afl11' else w+'m'
  fam=f'canonical|{window}'
  lab=f'{fam}|{sig}|{pl}|{guard}|cross|buffer{buf//60}m'+('|delayed' if delayed else '')
  base=scope_mask(D,'POOLED')&D.is_forward.to_numpy(bool)
  independent=D.game_key.map(KI.n_independent_sources).fillna(0).to_numpy()>0
  for coverage in ['all','ge3','independent_all']:
   mask=base.copy()
   if coverage=='ge3':mask &= D.n_subsequent.to_numpy()>=3
   if coverage=='independent_all':mask &= independent
   primary=(coverage=='all' and w!='afl11' and th is not None and not delayed and buf==0)
   kind='strategy' if coverage!='ge3' and w!='afl11' else 'diagnostic'
   result=maker12(D.loc[mask].reset_index(drop=True),subset_sim(sim,mask),'T1',fam,lab+'|'+coverage,
                  primary=primary,kind=kind,extra=ex)
   out.append(dict(label=lab+'|'+coverage,window=w,signal=sig,placement=pl,guard=guard,coverage=coverage,
                   buffer_seconds=buf,delayed=delayed,removed_quote_events=removed,result=result))
  print('done',lab,flush=True)
 C=data('contracts.parquet')
 for sp,z in C.groupby('sport'):
  tr=z[~z.is_forward];te=z[z.is_forward]
  if len(tr) and len(te):
   ov=len(set(tr.game_key)&set(te.game_key));assert ov==0
   assert tr.game_date.max()<te.game_date.min()
   FOLDS.append(dict(track='T1',sport=sp,train_max=str(tr.game_date.max()),test_min=str(te.game_date.min()),game_overlap=ov))
 return dict(cells=out)

def logit(p):
 p=np.clip(np.asarray(p,float),1e-5,1-1e-5)
 return np.log(p/(1-p))

def fit13(train,test,features,lam=.01,nonlinear=False):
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
 if nonlinear:
  from sklearn.ensemble import HistGradientBoostingClassifier
  # Learn residual direction with shallow trees; blend fixed 50/50 with the market.
  A=np.column_stack([off,X]);B=np.column_stack([offt,T])
  if len(np.unique(y[keep]))<2:return 1/(1+np.exp(-offt)),{}
  m=HistGradientBoostingClassifier(max_iter=60,max_depth=2,learning_rate=.05,min_samples_leaf=60,l2_regularization=10,random_state=13)
  m.fit(A[keep],y[keep])
  p=.5*m.predict_proba(B)[:,1]+.5/(1+np.exp(-offt))
  return p,{}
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

def settle(v):
 push=np.abs(v)<1e-9
 return push

def build_nfl_api():
 if 'nfl_event_odds_clean.parquet' in CACHE:return
 G=data('nfl_games.parquet')
 TM=json.load(open(find('team_mapping.json')))['afl4_team_map']['NFL']
 AL={'LA':'LAR','JAC':'JAX','WSH':'WAS','LVR':'LV','OAK':'LV','SD':'LAC','STL':'LAR'}
 old={'Oakland Raiders':'LV','San Diego Chargers':'LAC','St. Louis Rams':'LAR','St Louis Rams':'LAR','Washington Football Team':'WAS','Washington Redskins':'WAS'}
 def code(x):
  x=str(x);x=old.get(x,TM.get(x,x));return AL.get(x,x)
 idx=collections.defaultdict(list)
 for r in G.itertuples():idx[(str(r.game_date),r.home,r.away)].append(r)
 O=data('nfl_event_odds.parquet').copy()
 O=O[O.market.isin(['totals','spreads'])&(O.kind.isin(['open','close']))].copy()
 O=O[~O.bookmaker.astype(str).str.lower().isin(['kalshi','polymarket','betfair_ex_eu','betfair_ex_uk','betfair_ex_au','matchbook','smarkets'])].copy()
 price=pd.to_numeric(O.price,errors='coerce')
 O['imp']=np.where(price<=-100,-price/(-price+100),np.where(price>=100,100/(price+100),np.nan))
 O['family']=O.market.map({'totals':'Total','spreads':'Spread'})
 O['first']=np.where(O.family=='Total',O.outcome=='Over',O.outcome==O.home_team)
 second=np.where(O.family=='Total',O.outcome=='Under',O.outcome==O.away_team)
 O=O[(O['first'].astype(bool)|second)&O.imp.notna()].copy()
 pt=pd.to_numeric(O.point,errors='coerce')
 O['line']=np.where(O.family=='Total',pt,np.where(O['first'].astype(bool),pt,-pt))
 O=O[np.isfinite(O.line)].copy()
 out=[]
 if len(O):
  sk=['event_id','family','kind']
  ch=O.groupby(sk).snapshot_epoch.agg(['min','max']).reset_index()
  ch['chosen']=np.where(ch.kind=='open',ch['min'],ch['max'])
  O=O.merge(ch[sk+['chosen']],on=sk)
  O=O[O.snapshot_epoch==O.chosen]
  keys=['event_id','game_date','home_team','away_team','family','kind','bookmaker','line','snapshot_epoch']
  pv=O.pivot_table(index=keys,columns='first',values='imp',aggfunc='median').reset_index()
  if True in pv and False in pv:
   pv=pv.dropna(subset=[True,False])
   pv=pv[(pv[True]+pv[False]).between(.95,1.25)].copy()
   pv['fair']=pv[True]/(pv[True]+pv[False])
   Q=pv.groupby(['event_id','game_date','home_team','away_team','family','kind','line','snapshot_epoch'],as_index=False).agg(
      p1=(True,'median'),p2=(False,'median'),fair=('fair','median'),n_books=('bookmaker','nunique'))
   Q['dist']=(Q.fair-.5).abs()
   Q=Q.sort_values(['n_books','dist','line'],ascending=[False,True,True]).drop_duplicates(['event_id','family','kind'])
   for r in Q.itertuples():
    for off in [0,-1]:
     dd=(pd.Timestamp(r.game_date)+pd.Timedelta(days=off)).strftime('%Y-%m-%d')
     cand=idx.get((dd,code(r.home_team),code(r.away_team)),[])
     if len(cand)==1:
      g=cand[0]
      out.append(dict(sport='NFL',gid=str(g.gid),game_key=g.game_key,game_date=g.game_date,market=r.family,phase=r.kind,
        line=float(r.line),p1=float(r.p1),p2=float(r.p2),fair=float(r.fair),n_books=int(r.n_books),
        snapshot_epoch=float(r.snapshot_epoch),source='event_odds'))
      break
 S=data('nfl_odds_api_sharp.parquet').copy()
 cols=list(S.columns)
 A=pd.concat([pd.DataFrame(out,columns=cols),S],ignore_index=True)
 A['gid']=A.gid.astype(str)
 A=A.drop_duplicates(['gid','market','phase'],keep='first').reset_index(drop=True)
 assert (A.game_date.astype(str)<=MAXD).all()
 A.to_parquet(OUT/'nfl_event_odds_clean.parquet',index=False,compression='zstd')
 CACHE['nfl_event_odds_clean.parquet']=A


def nfl_dataset(market,pricing):
 G=data('nfl_games.parquet').copy()
 G=G[np.isfinite(G.hs)&np.isfinite(G.away_score)&np.isfinite(G.sp)&np.isfinite(G.tl)].copy()
 std=110/210
 G['line']=G.tl if market=='Total' else -G.sp
 G['price']=std;G['price2']=std;G['fair']=.5
 G['actual_vig']=False
 if pricing=='recorded':
  a,b=('over_price','under_price') if market=='Total' else ('home_spread_price','away_spread_price')
  p1=pd.to_numeric(G[a],errors='coerce').to_numpy(float);p2=pd.to_numeric(G[b],errors='coerce').to_numpy(float)
  ref=G.nflverse_total if market=='Total' else G.nflverse_spread
  same=np.isclose(ref.to_numpy(float),(G.tl if market=='Total' else G.sp).to_numpy(float))
  ok=np.isfinite(p1)&np.isfinite(p2)&(p1+p2>=.95)&(p1+p2<=1.25)&same
  if market=='Total':
   q1=G.sbr_over_price.to_numpy(float);q2=G.sbr_under_price.to_numpy(float)
   alt=~ok&np.isfinite(q1)&np.isfinite(q2)&(q1+q2>=.95)&(q1+q2<=1.25)&np.isclose(G.sbr_close_total.to_numpy(float),G.tl.to_numpy(float))
   p1=np.where(alt,q1,p1);p2=np.where(alt,q2,p2);ok=ok|alt
  G.loc[ok,'price']=p1[ok];G.loc[ok,'price2']=p2[ok]
  G.loc[ok,'fair']=p1[ok]/(p1[ok]+p2[ok]);G.loc[ok,'actual_vig']=True
 elif pricing in ['api_open','api_close','sbr_open']:
  if pricing=='sbr_open':
   G=G[G.sbr_open_total.notna()].copy() if market=='Total' else G.iloc[:0].copy()
   G['line']=G.sbr_open_total
  else:
   phase='open' if pricing=='api_open' else 'close'
   build_nfl_api()
   O=data('nfl_event_odds_clean.parquet')
   O=O[(O.market==market)&(O.phase==phase)].drop_duplicates('gid')
   G=G.drop(columns=['line','price','price2','fair','actual_vig']).merge(
      O[['gid','line','p1','p2','fair']].rename(columns={'p1':'price','p2':'price2'}),on='gid',how='inner')
   G['actual_vig']=True
 G=G.sort_values(['game_date','gid']).reset_index(drop=True)
 if not len(G):return G
 margin=G.hs-G.away_score
 v=G.hs+G.away_score-G.line if market=='Total' else margin+G.line
 push=np.abs(v)<1e-9
 G['hit']=(v>0).astype(float);G['hit2']=(v<0).astype(float)
 G['pay']=np.where(push,G.price,G.hit);G['pay2']=np.where(push,G.price2,G.hit2)
 G['total_level']=G.line if market=='Total' else G.tl
 G['abs_spread']=G.sp.abs() if market=='Total' else G.line.abs()
 G['home_spread_line']=G.line if market=='Spread' else -G.sp
 G['prior_total']=G.prior_total+G.tl-G.line if market=='Total' else G.prior_total
 G['prior_margin_vs_line']=G.prior_margin+G.home_spread_line
 G['wind_x_total']=G.wind*(G.total_level-44)
 G['qb_diff']=G.qb_away_backup-G.qb_home_backup
 return G

NFL_TOTAL=['wind','wind_high','cold','temp','indoor','division','rest_diff','short_rest','pace','abs_spread','total_level','prior_total','prior_ou','turf','weather_missing']
NFL_SPREAD=['wind','cold','indoor','division','rest_diff','short_rest','pace','abs_spread','home_spread_line','total_level','prior_margin','prior_margin_vs_line','prior_ats','home_field']
NFL_SAFE_TOTAL=[c for c in NFL_TOTAL if c not in ['wind','wind_high','cold','temp','weather_missing','wind_x_total']]
NFL_SAFE_SPREAD=[c for c in NFL_SPREAD if c not in ['wind','cold']]

def choose(O,th,fee=0.):
 p=O.pred.to_numpy(float)
 c1=O.price.to_numpy(float);c2=O.price2.to_numpy(float)
 c1=c1+fee*c1*(1-c1);c2=c2+fee*c2*(1-c2)
 e1=p-c1;e2=(1-p)-c2
 first=e1>=e2
 edge=np.where(first,e1,e2)
 Z=O.copy()
 Z['bet_price']=np.where(first,O.price,O.price2)
 Z['bet_pay']=np.where(first,O.pay,O.pay2)
 Z['bet_hit']=np.where(first,O.hit,O.hit2)
 Z['first_side']=first
 Z=Z.loc[np.isfinite(edge)&(edge>th)].copy()
 return Z.reset_index(drop=True)

def bet(Z,track,fam,label,extra,fee=0.,kind='strategy',primary=False):
 Z=Z.copy()
 if len(Z):
  Z['hit']=Z.bet_hit
 return evaluate(Z,track,fam,fam+'|'+label,price=Z.bet_price.to_numpy(float) if len(Z) else np.array([]),
   pay=Z.bet_pay.to_numpy(float) if len(Z) else np.array([]),fee=fee,kind=kind,primary=primary,extra=extra)

def brier(O,track,fam,label,extra):
 Z=O[np.abs(O.pay-O.hit)<1e-6].reset_index(drop=True)
 if not len(Z):return dict(n=0)
 y=Z.hit.to_numpy(float);p=Z.pred.to_numpy(float);b=Z.fair.to_numpy(float)
 # Positive diagnostic means improvement over market.
 d=logdiag(track,fam,fam+'|'+label,Z,(y-b)**2-(y-p)**2,extra=extra)
 return dict(n=len(Z),games=int(Z.game_key.nunique()),dates=int(Z.game_date.nunique()),
   brier_model=float(np.mean((y-p)**2)),brier_market=float(np.mean((y-b)**2)),
   improvement=float(np.mean((y-b)**2-(y-p)**2)),t_game=d['t_game'],t_date=d['t_date'])

def track2(s):
 plan={
 9:('Total','standard','ridge',.01),
 10:('Total','recorded','ridge',.01),
 11:('Spread','standard','ridge',.01),
 12:('Spread','recorded','ridge',.01),
 13:('Total','standard','no_observed_weather',.03),
 14:('Spread','standard','no_observed_weather',.03),
 15:('Total','standard','trees',None),
 16:('Spread','standard','trees',None),
 17:('Total','api','ridge',.01)
 }
 market,pricing,model,lam=plan[s]
 if s==17:
  out=[]
  for mk in ['Total','Spread']:
   for pr in ['api_open','api_close']+(['sbr_open'] if mk=='Total' else []):
    out.append(run_nfl(mk,pr,'ridge',.03))
  return dict(models=out)
 if s in [13,14]:
  return dict(models=[run_nfl(market,pricing,model,lam),run_nfl(market,'recorded',model,lam)])
 return dict(models=[run_nfl(market,pricing,model,lam)])

def run_nfl(market,pricing,model,lam):
 D=nfl_dataset(market,pricing)
 fam=f'NFL|{market}|{pricing}|{model}'
 ex=dict(sport_scope='NFL',price_type='real_sportsbook',dataset=pricing,market=market)
 if model=='no_observed_weather':
  features=NFL_SAFE_TOTAL if market=='Total' else NFL_SAFE_SPREAD
 else:
  features=NFL_TOTAL if market=='Total' else NFL_SPREAD
 if not len(D):return dict(family=fam,skipped='no data')
 pred=np.full(len(D),np.nan);coef={};seen=set()
 # Sparse API data: train on all earlier seasons of the corresponding closing-line dataset,
 # then evaluate only the API-priced games. Never train on the same or later season.
 base=None
 if pricing in ['api_open','api_close','sbr_open']:
  base=nfl_dataset(market,'standard')
 for season in range(2010,2027):
  te=(D.season==season).to_numpy()
  if not te.any():continue
  test=D.loc[te]
  source=D if base is None else base
  train=source[(source.season<season)&(source.game_date<test.game_date.min())]
  if len(train)<100:continue
  tg=set(train.game_key);eg=set(test.game_key)
  assert not(tg&eg) and not(seen&eg)
  assert train.game_date.max()<test.game_date.min()
  seen|=eg
  p,c=fit13(train,test,features,lam=lam or .01,nonlinear=(model=='trees'))
  pred[te]=p;coef[str(season)]=c
  FOLDS.append(dict(track='T2',family=fam,season=season,train_max=str(train.game_date.max()),
    test_min=str(test.game_date.min()),test_max=str(test.game_date.max()),train_games=len(tg),test_games=len(eg),game_overlap=0))
 O=D.loc[np.isfinite(pred)].copy().reset_index(drop=True)
 O['pred']=pred[np.isfinite(pred)]
 if not len(O):return dict(family=fam,skipped='no out-of-sample predictions',rows=len(D))
 cells=[]
 periods={'2010-2026':np.ones(len(O),bool),'2010-2019':(O.season<2020).to_numpy(),'2020-2026':(O.season>=2020).to_numpy()}
 briers={}
 for per,m in periods.items():
  briers[per]=brier(O.loc[m].reset_index(drop=True),'T2',fam,'brier_improvement|'+per,ex)
 kind='strategy' if model=='no_observed_weather' else 'diagnostic'
 if pricing=='sbr_open':kind='hypothetical_passive'
 for th in [0.,.02,.04,.06]:
  Zall=choose(O,th)
  for per in periods:
   Z=Zall if per=='2010-2026' else Zall[Zall.season<2020] if per=='2010-2019' else Zall[Zall.season>=2020]
   Z=Z.reset_index(drop=True)
   r=bet(Z,'T2',fam,f'edge>{th:.2f}|{per}',dict(ex,seasons=int(Z.season.nunique()) if len(Z) else 0),
         kind=kind,primary=(th in [.02,.04,.06] and per=='2010-2026'))
   cells.append(dict(threshold=th,period=per,result=r))
  if th in [.02,.04]:
   for side in [True,False]:
    Z=Zall[Zall.first_side==side].reset_index(drop=True)
    if market=='Total':name='Over' if side else 'Under'
    else:name='Home' if side else 'Away'
    bet(Z,'T2',fam,f'edge>{th:.02f}|side={name}',ex,kind='diagnostic')
   if market=='Spread':
    fav=np.where(Zall.first_side,Zall.line<0,Zall.line>0)
    dog=np.where(Zall.first_side,Zall.line>0,Zall.line<0)
    for name,m in [('Fav',fav),('Dog',dog)]:
     bet(Zall.loc[m].reset_index(drop=True),'T2',fam,f'edge>{th:.02f}|side={name}',ex,kind='diagnostic')
   if pricing in ['recorded','api_open','api_close']:
    Z=Zall[Zall.actual_vig.astype(bool)].reset_index(drop=True)
    cells.append(dict(threshold=th,period='actual_vig_only',result=bet(Z,'T2',fam,f'edge>{th:.02f}|actual_vig_only',ex,kind=kind)))

 perseason=[]
 for season in range(2010,2027):
  Q=O[O.season==season]
  row=dict(season=season,games=int(Q.game_key.nunique()))
  for th in [.02,.04,.06]:
   Z=choose(Q,th) if len(Q) else Q
   if len(Q):
    r=bet(Z,'T2',fam,f'edge>{th:.02f}|season={season}',ex,kind='diagnostic')
   else:r=dict(n=0)
   row[f'edge>{th:.02f}']=r
  perseason.append(row)
 return dict(family=fam,market=market,pricing=pricing,model=model,features=features,rows=len(D),oos_games=int(O.game_key.nunique()),
   actual_vig_oos=int(O.actual_vig.sum()),min_date=str(O.game_date.min()),max_date=str(O.game_date.max()),
   brier=briers,cells=cells,per_season=perseason,last_coefficients=coef[max(coef)] if coef else {})

def track3_one(s,override=None):
 plan={
 18:('NBA','odds_api_close',.01),19:('NFL','odds_api_close',.01),
 20:('NHL','odds_api_close',.01),21:('NCAAF','odds_api_close',.01),
 22:('MLB','odds_api_close',.01),23:('NCAAB','odds_api_close',.01),
 24:('NBA','odds_api_kalshi',.01),25:('NFL','odds_api_kalshi',.01),
 26:('NHL','odds_api_kalshi',.01),27:('NCAAF','odds_api_kalshi',.01),
 28:('NCAAB','odds_api_kalshi',.01),29:('POOLED','odds_api_open',.03)
 }
 sp,ds,lam=plan[s]
 if override is not None:ds=override
 if sp=='POOLED':
  D=pd.concat([data(f'paid_{x}.parquet') for x in CORE],ignore_index=True)
 else:D=data(f'paid_{sp}.parquet').copy()
 D=D[D.dataset==ds].copy()
 out=[]
 if not len(D):return dict(models=[],coverage=dict(sport=sp,dataset=ds,rows=0,gap='No eligible multi-date paid-data rows.'))
 if sp=='POOLED':
  groups=[(a,b,d) for (a,b),d in D.groupby(['sport','market'])]
 else:groups=[(sp,b,d) for b,d in D.groupby('market')]
 for sport,market,Q in groups:
  Q=Q.sort_values(['game_date','game_key']).reset_index(drop=True)
  fam=f'{sport}|{ds}|{market}'
  fee=.07 if ds=='odds_api_kalshi' else 0.
  ex=dict(sport_scope=sport,price_type='kalshi' if fee else 'real_sportsbook',dataset=ds,market=market)
  if ds=='odds_api_kalshi':
   K=data('canonical_tipoff_utc.parquet').set_index('game_key')
   ct=Q.game_key.map(K.canonical_tip)
   deadline=np.minimum(Q.commence_epoch.to_numpy(float),ct.fillna(Q.commence_epoch).to_numpy(float))
   Q=Q[Q.quote_epoch.to_numpy(float)<deadline].reset_index(drop=True)
   features=['p_sb_minus_mid','p_sb_move','p_n_books','p_fair_sd','p_lag','p_bidask','p_minutes']
  else:
   features=['p_line','p_abs_line','p_overround','p_fair_sq']
   if ds=='odds_api_close':features+=['p_line_move','p_fair_move','p_has_open']
  if len(Q):
   assert (Q.groupby('game_key').game_date.nunique()==1).all()
  dates=np.array(sorted(Q.game_date.astype(str).unique()))
  cov=dict(family=fam,sport=sport,dataset=ds,market=market,rows=len(Q),games=int(Q.game_key.nunique()),dates=len(dates))
  if len(Q)<80 or len(dates)<6:
   cov['skipped']='Insufficient chronological paid-data rows for walk-forward testing.'
   out.append(cov);continue
  def seas(d):
   y=int(d[:4]);m=int(d[5:7])
   if sport=='MLB':return y
   if sport in ['NFL','NCAAF']:return y if m>=3 else y-1
   return y if m>=8 else y-1
  Q['season']=[seas(str(d)) for d in Q.game_date]
  counts=Q.groupby('season').size()
  usable=[int(z) for z in counts.index if counts[z]>=80]
  folds=[]
  if len(usable)>=2:
   starts=sorted(set(str(Q.loc[Q.season==z,'game_date'].min()) for z in usable[1:]))
   for i,a in enumerate(starts):folds.append((a,starts[i+1] if i+1<len(starts) else '9999-12-31','season'))
  else:
   cuts=sorted(set(str(dates[int(len(dates)*q)]) for q in [.35,.55,.70,.85]))
   for i,a in enumerate(cuts):folds.append((a,cuts[i+1] if i+1<len(cuts) else '9999-12-31','chronological_block'))
  pred=np.full(len(Q),np.nan);seen=set();last={}
  for fi,(a,b) in enumerate([(a,b) for a,b,_ in folds]):
   tr=(Q.game_date< a).to_numpy();te=((Q.game_date>=a)&(Q.game_date<b)).to_numpy()
   if tr.sum()<40 or not te.any():continue
   train=Q.loc[tr];test=Q.loc[te]
   tg=set(train.game_key);eg=set(test.game_key)
   assert not(tg&eg) and not(seen&eg)
   assert train.game_date.max()<test.game_date.min()
   seen|=eg
   pred[te],last=fit13(train,test,features,lam=lam)
   FOLDS.append(dict(track='T3',family=fam,fold=fi,train_max=str(train.game_date.max()),test_min=str(test.game_date.min()),
      test_max=str(test.game_date.max()),game_overlap=0))
  O=Q.loc[np.isfinite(pred)].copy().reset_index(drop=True)
  O['pred']=pred[np.isfinite(pred)]
  cov['oos_rows']=len(O)
  if not len(O):
   cov['skipped']='No out-of-sample predictions.';out.append(cov);continue
  cov['brier']=brier(O,'T3',fam,'brier_improvement',ex)
  cov['features']=features;cov['last_coefficients']=last;cov['cells']=[]
  for th in [0.,.02,.04,.06]:
   Z=choose(O,th,fee)
   r=bet(Z,'T3',fam,f'edge>{th:.02f}',ex,fee=fee,primary=th in [.02,.04])
   cov['cells'].append(dict(threshold=th,result=r))
  if fee:
   # Compare model against sportsbook fair probability as an additional diagnostic.
   Z=O.copy()
   Z['sportsbook_fair']=np.clip(Z.fair+Z.p_sb_minus_mid,1e-5,1-1e-5)
   keep=np.abs(Z.pay-Z.hit)<1e-6
   cov['brier_sportsbook']=float(np.mean((Z.loc[keep,'hit']-Z.loc[keep,'sportsbook_fair'])**2))
  out.append(cov)
 return dict(models=out,coverage=dict(sport=sp,dataset=ds,rows=len(D)))

def track3(s):
 if s in [21,22]:
  sets=['ncaaf_draftkings_close','ncaaf_draftkings_open'] if s==21 else ['mlb_sbr']
  rs=[track3_one(s,x) for x in sets]
  return dict(models=[m for r in rs for m in r['models']],
    coverage=dict(sport=rs[0]['coverage']['sport'],dataset=','.join(sets),rows=sum(r['coverage']['rows'] for r in rs),
      gap='No usable historical Odds API rows for this sport; tested other real sportsbook exports instead.'))
 return track3_one(s)

def fnum(x):
 try:
  v=float(x)
  return v if np.isfinite(v) else None
 except:return None
def truth(x):return str(x).strip().lower() in ['true','1','yes']
def reg_batch(p):
 s=str(p)
 if 'afl3_priced_tail_and_piecewise_cal' in s:return 4
 m=re.search(r'afl(\d+)',s)
 return int(m.group(1)) if m else None

def registry_scan(b):
 import csv
 csv.field_size_limit(10_000_000)
 R=IN/'registry'
 files=[p for p in sorted(R.rglob('*')) if p.is_file() and reg_batch(p.relative_to(R))==b]
 runs={};summaries=[];candidates=[];ledgers=[];reports=[]
 for p in files:
  rel=str(p.relative_to(R))
  if p.suffix=='.json':
   d=json.load(open(p))
   if isinstance(d,dict) and 'batch_id' in d and isinstance(d.get('jobs'),list):
    js=d['jobs']
    runs[d['batch_id']]=dict(batch_id=d['batch_id'],path=rel,shards=len(js),
     succeeded=sum(j.get('status')=='succeeded' for j in js),deleted=sum(bool(j.get('deleted')) for j in js),
     cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in js),cleanup_errors=d.get('cleanup_errors',[]))
   elif p.name in ['summary.json','afl1_first_batch_summary.json']:summaries.append((rel,d))
   elif p.name=='candidates.json':candidates.append((rel,d))
  elif p.name=='multiple_testing_ledger.csv':
   with open(p,newline='') as f:ledgers.append((rel,list(csv.DictReader(f))))
  elif p.suffix=='.md':reports.append((rel,p.read_text()))
 rows=[]
 def add(track,family,hyp,r,source):
  roi=fnum(r.get('level_effect'))
  if roi is None:roi=fnum(r.get('roi_net'))
  rows.append(dict(batch=b,track=str(track),family=str(family),hypothesis=str(hyp),
   effect=fnum(r.get('effect')),roi=roi,t_game=fnum(r.get('t_game')),t_date=fnum(r.get('t_date')),
   n=fnum(r.get('n',r.get('forward_n',r.get('n_forward_rows')))),
   games=fnum(r.get('games',r.get('forward_n_games',r.get('n_games')))),
   dates=fnum(r.get('dates',r.get('n_dates'))),promoted=truth(r.get('promoted',False)),
   shadow=truth(r.get('shadow',r.get('shadow_only',False))) or 'NCAAB' in str(family)+str(hyp),
   kind=str(r.get('kind',r.get('metric',''))),source=source))
 if ledgers:
  for rel,L in ledgers:
   for r in L:
    if b==3:
     fam='|'.join(str(r.get(k,'')) for k in ['sport','dataset','price_source','test_window'])
     add(r.get('track',''),fam,fam+'|'+str(r.get('version',''))+'|'+str(r.get('metric','')),r,rel)
    else:add(r.get('track',''),r.get('family',''),r.get('hypothesis',''),r,rel)
 elif b in [2,4] and candidates:
  rel,d=candidates[0]
  L=d if isinstance(d,list) else d.get('candidates',[])
  for r in L:
   if b==2:
    fam=str(r.get('sport',''))+'|'+str(r.get('segment',''))
    add(r.get('track',''),fam,fam+'|'+str(r.get('candidate','')),r,rel)
   else:
    c=str(r.get('candidate',''))
    add('candidates','|'.join(c.split('|')[:2]),c,r,rel)
 elif b==1 and summaries:
  rel,d=summaries[0]
  for r in d.get('strategy_cells',[]):
   z=dict(r);v=fnum(r.get('roi_net_pct'));z['level_effect']=v/100 if v is not None else None
   z['effect']=z['level_effect'];z['t_game']=r.get('t_cluster_pnl');z['games']=r.get('n_games')
   fam=str(r.get('sport'))+'|'+str(r.get('test_season'))
   add('strategy_cells',fam,fam+'|'+str(r.get('predictor'))+'|'+str(r.get('rule')),z,rel)
  for r in d.get('brier_vs_fair',[]):
   z=dict(r);z['effect']=r.get('brier_diff_vs_fair');z['t_game']=r.get('t_cluster_brier_diff');z['kind']='diagnostic'
   fam=str(r.get('sport'))+'|'+str(r.get('test_season'))
   add('brier_vs_fair',fam,fam+'|'+str(r.get('predictor'))+'|brier',z,rel)
 unique={}
 for r in rows:
  key=(r['track'],r['family'],re.sub(r'\|repeat shard \d+$','',r['hypothesis']))
  unique.setdefault(key,r)
 families=collections.defaultdict(list)
 for r in unique.values():families[(r['track'],r['family'])].append(r)
 famout=[]
 for (tr,fa),L in families.items():
  rois=[r['roi'] for r in L if r['roi'] is not None]
  substantial=[r for r in L if r['roi'] is not None and (r['games'] or 0)>=30]
  famout.append(dict(track=tr,family=fa,hypotheses=len(L),roi_tests=len(rois),
   negative_roi=sum(v<0 for v in rois),positive_roi=sum(v>0 for v in rois),
   median_roi=float(np.median(rois)) if rois else None,promoted=sum(r['promoted'] for r in L),
   worst=min(substantial,key=lambda r:r['roi']) if substantial else None,
   best=max(substantial,key=lambda r:r['roi']) if substantial else None))
 final=None
 for rel,d in summaries:
  if not isinstance(d,dict):continue
  if isinstance(d.get('batch'),dict) and 'shards' in d['batch']:final=int(d['batch']['shards'])
  elif b==1:final=int(d.get('batch',{}).get('jobs_total',0))
  elif b==2:final=int(d.get('shards',0))
  elif b==3:final=int(str(d.get('final_shards_ok','0/0')).split('/')[-1])
  elif b==4:final=int(d.get('n_ok',0))
 if final is None:
  for rel,d in summaries:
   if not isinstance(d,dict):continue
   for obj in [d,d.get('telemetry',{}),d.get('batch',{})]:
    if not isinstance(obj,dict):continue
    for k in ['final_shards_succeeded','shards_ok','shards','shard_results_ok']:
     v=obj.get(k)
     if isinstance(v,int):final=v;break
     if isinstance(v,str) and re.fullmatch(r'\d+/\d+',v):final=int(v.split('/')[0]);break
    if final is not None:break
   if final is not None:break
 title=reports[0][1].splitlines()[0].lstrip('# ').strip() if reports else 'AFL-'+str(b)
 promoted=sum(r['promoted'] for r in unique.values())
 return dict(batch=b,title=title,files=[str(p.relative_to(R)) for p in files],runs=list(runs.values()),
  final_shards=final,launched_shards=sum(r['shards'] for r in runs.values()),
  cost_usd=sum(r['cost_usd'] for r in runs.values()),logged_hypotheses=len(rows),unique_hypotheses=len(unique),
  recorded_promoted_flags=promoted,promoted_after_review=0 if b in [1,2,3,4] else promoted,
  hypothesis_source='ledger' if ledgers else 'candidates' if b in [2,4] else 'summary excerpt',
  families=famout),list(unique.values())

DEAD=[
 ('D1','Generic calibration and model shrinkage',[1,2,3,4,10],'Repeated generic calibration and shrinkage did not produce a promotable betting edge.',[(2,'Promoted after caveats: 0'),(3,'No AFL-3 candidate is promoted')]),
 ('D2','Right-tail totals and alternate-line boosters',[2,4],'Right-tail and priced tail-total sweeps did not clear the promotion bar.',[(4,'0 non-shadow candidates promoted')]),
 ('D3','Long-ticket exposure caps and rollover staking',[6,7,8],'Exposure caps did not create a stable edge; the selected-ticket three-leg rollover failed on the full board.',[(8,'13.2%')]),
 ('D4','Blind high-probability Kalshi favorites and blind contrarian fades',[8,9,10],'Kalshi midpoints are well calibrated. Crossing the spread and paying fees removes the apparent edge.',[(8,'1.50'),(9,'15.5%')]),
 ('D5','Passive maker orders assuming no adverse selection',[10,11],'Hypothetical passive-bid profit disappeared under simulated market fills.',[(11,'2.66')]),
 ('D6','NFL passing and NHL spread pockets as structural mispricings',[10,11],'Multi-season NFL base rates and NHL sportsbook comparisons did not confirm these pockets.',[(11,'82.4%'),(11,'-3.50')]),
 ('D7','Post-steam passive bidding conditioned on future quote availability',[11,12],'Profit was concentrated in a small subset selected by future quote availability.',[(12,'54.3%')]),
 ('D8','Dabble parlays using assumed standard payout tables',[11,12],'Recorded Dabble results were negative and too few payout adjustments were recorded.',[(11,'78.3%')])
]
def report_evidence(b,needle):
 R=IN/'registry'
 for p in sorted(R.rglob('*.md')):
  if reg_batch(p.relative_to(R))!=b:continue
  for i,l in enumerate(p.read_text().splitlines(),1):
   if needle.lower() in l.lower():
    return [dict(batch=b,path=str(p.relative_to(R)),line=i,text=l.strip()[:1000])]
 return []
def pct(x):return '—' if x is None else format(100*x,'+.1f')+'%'

def track4(s):
 assigned={30:[1,2],31:[3,4],32:[5,6],33:[7,8],34:[9,10],35:[11,12]}[s]
 if s!=35:return dict(batches=[registry_scan(b)[0] for b in assigned])
 batches=[];allrows=[]
 for b in range(1,13):
  d,rows=registry_scan(b);batches.append(d);allrows.extend(rows)
 return dict(batches=[d for d in batches if d['batch'] in assigned],master=build_master(batches,allrows))

def build_master(batches,allrows):
 cross=set(re.sub(r'\s+',' ',r['hypothesis'].strip().lower()) for r in allrows)
 dead=[]
 for ident,topic,bs,conclusion,needles in DEAD:
  ev=[]
  for b,n in needles:ev+=report_evidence(b,n)
  dead.append(dict(id=ident,topic=topic,batches=bs,conclusion=conclusion,evidence=ev,
   evidence_verified=len(ev)==len(needles),status='closed_for_existing_data'))
 family_dead=[]
 for b in batches:
  for f in b['families']:
   if f['roi_tests']>=3 and f['negative_roi']==f['roi_tests']:
    family_dead.append(dict(batch=b['batch'],track=f['track'],family=f['family'],tests=f['roi_tests'],median_roi=f['median_roi'],worst=f['worst']))
 watch=[]
 specs=[
 (9,'NBA spread model fade','Positive but noisy fades at real opposite asks.',['38.0%']),
 (10,'NFL passing YES 0.85–0.90','Earlier positive pocket; AFL-11 did not confirm a structural mispricing. Low-priority paper observation only.',['98.3%']),
 (12,'NFL multi-season totals','Positive but statistically insignificant in AFL-12; retested in AFL-13.',['15.9%']),
 (7,'Short cross-game combo execution','Short combos fill closer to posted prices; this is an execution observation, not a standalone edge.',['0.977'])]
 for b,name,desc,needles in specs:
  ev=[]
  for n in needles:ev+=report_evidence(b,n)
  watch.append(dict(batch=b,name=name,description=desc,evidence=ev,status='paper_only'))
 gaps=[
 dict(gap='Point-in-time paid analytics',needed='Daily archived PFF, Evolving-Hockey, Basketball Index, Cleaning the Glass, and KenPom snapshots with capture timestamps across multiple seasons. Dec 26 snapshots cannot be applied to historical games.'),
 dict(gap='Synchronized pregame market data',needed='Minute-level Kalshi order books and trades synchronized with sharp sportsbook quotes and one authoritative scheduled start, especially NFL and NCAAF.'),
 dict(gap='Historical opening and closing prices',needed='Multi-season opening and closing sportsbook lines with actual two-sided prices for all core sports, including MLB.'),
 dict(gap='Timestamped injuries and weather forecasts',needed='Injury, lineup, and weather-forecast publications timestamped before each decision.'),
 dict(gap='Maker queue and fill data',needed='Queue position, order duration, cancellations, and trade-through records.'),
 dict(gap='Dabble payout adjustments',needed='Displayed and settled Dabble multipliers for every leg and slip, including losing slips.')]
 totals=dict(batches=len(batches),final_shards=sum(b['final_shards'] or 0 for b in batches),
  launched_shards=sum(b['launched_shards'] for b in batches),cloud_runs=sum(len(b['runs']) for b in batches),
  spend_usd=sum(b['cost_usd'] for b in batches),logged_hypotheses=sum(b['logged_hypotheses'] for b in batches),
  unique_hypotheses_within_batch=sum(b['unique_hypotheses'] for b in batches),
  unique_hypothesis_names_across_batches=len(cross),promoted=sum(b['promoted_after_review'] for b in batches))
 notes=[
 'AFL-4 is stored in outputs/afl3_priced_tail_and_piecewise_cal; its summary identifies it as AFL-4.',
 'Spend includes main runs, retries, and recorded cloud staging, deduplicated by Agent37 batch ID.',
 'Final shards are completed logical shards; launched shards also count retries and staging.',
 'Hypotheses are deduplicated by track, family, and hypothesis within each batch. AFL-1 retains only a summary excerpt; AFL-2 and AFL-4 use candidate lists because no ledger CSV exists.',
 'The cross-batch count merges identical hypothesis strings only; differently named tests can still overlap.']
 master=dict(version='AFL-13',scope='AFL-1 through AFL-12',totals=totals,accounting_notes=notes,
  batches=[{k:v for k,v in b.items() if k!='families'} for b in batches],
  closed_dead_ends=dead,closed_negative_families=family_dead,paper_watchlists=watch,data_gaps=gaps)
 save('master_afl1_to_12_registry.json',master)
 L=['# Master registry — AFL-1 through AFL-12','','Research and paper trading only. Data cutoff: 2026-12-26.','',
 '- Batches: **'+str(totals['batches'])+'**',
 '- Shards: **'+str(totals['final_shards'])+'** completed logical shards; **'+str(totals['launched_shards'])+'** launched including retries and staging.',
 '- Estimated Agent37 spend: **$'+format(totals['spend_usd'],'.4f')+'**',
 '- Hypotheses: **'+format(totals['unique_hypotheses_within_batch'],',')+'** unique within batch; **'+format(len(cross),',')+'** distinct names across batches; '+format(totals['logged_hypotheses'],',')+' logged records.',
 '- Promoted after review: **'+str(totals['promoted'])+'**','',
 '| Batch | Study | Final shards | Launched shards | Cost USD | Unique hypotheses | Source |',
 '|---|---|---:|---:|---:|---:|---|']
 for b in batches:
  L.append('| '+' | '.join(map(str,['AFL-'+str(b['batch']),b['title'].replace('|','/'),b['final_shards'],b['launched_shards'],format(b['cost_usd'],'.5f'),b['unique_hypotheses'],b['hypothesis_source']]))+' |')
 L+=['','## Closed dead-end registry','','Do not repeat these studies on the same historical data. Reopen only with materially new point-in-time data.','']
 for d in dead:
  L+=['### '+d['id']+' — '+d['topic'],'','Batches: '+', '.join('AFL-'+str(b) for b in d['batches'])+'. '+d['conclusion'],'']
  for e in d['evidence']:L.append('- AFL-'+str(e['batch'])+' ('+e['path']+':'+str(e['line'])+'): '+e['text'])
  L.append('')
 L+=['### Additional families with only negative recorded ROI','',str(len(family_dead))+' families had at least three ROI tests, all negative. The complete list is in the JSON registry.','',
 '| Batch | Family | Tests | Median ROI |','|---|---|---:|---:|']
 for f in sorted(family_dead,key=lambda x:x['median_roi'])[:40]:
  L.append('| AFL-'+str(f['batch'])+' | '+f['family'].replace('|',' / ')+' | '+str(f['tests'])+' | '+pct(f['median_roi'])+' |')
 L+=['','## Surviving paper watchlists','']
 for w in watch:
  L.append('- **'+w['name']+' (AFL-'+str(w['batch'])+')** — '+w['description'])
  for e in w['evidence']:L.append('  - '+e['path']+':'+str(e['line'])+': '+e['text'])
 L+=['','## Exact unfilled data gaps','']
 for g in gaps:L.append('- **'+g['gap']+':** '+g['needed'])
 L+=['','## Accounting notes','']+['- '+x for x in notes]
 (OUT/'master_afl1_to_12_registry.md').write_text('\n'.join(L)+'\n')
 return dict(totals=totals,dead_ends=len(dead),negative_families=len(family_dead))

def main():
 global SHARD
 ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=None);a=ap.parse_args()
 SHARD=a.shard if a.shard is not None else int(os.environ.get('AGENT37_SHARD_INDEX','0'))
 start=time.time();OUT.mkdir(parents=True,exist_ok=True)
 v=verify_inputs()
 if 0<=SHARD<=8:res=track1(SHARD)
 elif 9<=SHARD<=17:res=track2(SHARD)
 elif 18<=SHARD<=29:res=track3(SHARD)
 elif 30<=SHARD<=35:res=track4(SHARD)
 else:raise ValueError(SHARD)
 keys=[(r['track'],r['family'],r['hypothesis']) for r in LEDGER]
 assert len(keys)==len(set(keys)),[k for k,c in collections.Counter(keys).items() if c>1][:10]
 save('result.json',dict(version='AFL-13',shard=SHARD,runtime_seconds=time.time()-start,verification=v,folds=FOLDS,results=res,ledger=LEDGER))
 print('finished shard',SHARD,'tests',len(LEDGER),'seconds',round(time.time()-start,1),flush=True)

if __name__=='__main__':
 SHARD=36
 start=time.time();OUT.mkdir(parents=True,exist_ok=True)
 v=verify_inputs()
 res=run_nfl('Total','sbr_open','no_observed_weather',.03)
 save('result.json',dict(version='AFL-13',shard=36,runtime_seconds=time.time()-start,verification=v,folds=FOLDS,results=dict(models=[res]),ledger=LEDGER))

