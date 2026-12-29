#!/usr/bin/env python3
"""AFL-11 research/paper only. Hard cutoff 2026-12-26."""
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
 row=dict(version='AFL-11',track=track,shard=SHARD,family=family,hypothesis=hyp,kind='diagnostic',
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
 base=dict(version='AFL-11',track=track,shard=SHARD,family=family,hypothesis=hyp,kind=kind,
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

def opposite_index(S):
 if not hasattr(S,'_opp'):
  C=S.C
  key=pd.Series(C.cid.to_numpy(),index=C.ticker.astype(str)+'|'+C.side.astype(str))
  other=C.ticker.astype(str)+'|'+C.side.astype(str).map({'yes':'no','no':'yes'})
  S._opp=other.map(key).fillna(-1).astype(int).to_numpy()
 if not hasattr(S,'_evopp'):
  # Event-level mapping is unnecessary; build a reversed sequence on demand.
  pass
 return S._opp

def flipped(S):
 """Return a sequence object with YES/NO prices reversed, preserving trade information."""
 if hasattr(S,'_flip'):return S._flip
 import copy
 Z=copy.copy(S)
 Z.bid=1-S.ask;Z.ask=1-S.bid
 # Trade events are stored for both sides separately. Recover the complementary trade
 # by mapping opposite-side trade lows at the same timestamp.
 Z.low=np.full(len(S.t),np.nan);Z.last=1-S.last
 opp=opposite_index(S)
 tr=np.flatnonzero(np.isfinite(S.low))
 if len(tr):
  lookup={(int(S.cid[j]),float(S.t[j])):float(S.low[j]) for j in tr}
  for j in tr:
   o=int(opp[S.cid[j]])
   if o>=0:
    v=lookup.get((o,float(S.t[j])))
    if v is not None:Z.low[j]=1-v
 # The opposite stored low is the minimum opposite price, which equals 1 - maximum
 # of this side's trade price. It is therefore not an exact low for the flipped side.
 # Use only exact complementary information conservatively below.
 S._flip=Z
 return Z

def simulate_fade(S,idx,placement,guard,rule):
 Z=flipped(S)
 return simulate(Z,idx,placement,guard,rule,fade=False)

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

def spread_tier(s):
 return pd.cut(s,[-np.inf,.010001,.020001,.030001,.050001,np.inf],labels=['<=0.01','0.01-0.02','0.02-0.03','0.03-0.05','>0.05']).astype(str)

def ask_band(a):
 return pd.cut(a,[.05-EPS,.20-EPS,.50-EPS,.80-EPS,.90-EPS,.95-EPS,1.01],right=False,
   labels=['0.05-0.20','0.20-0.50','0.50-0.80','0.80-0.90','0.90-0.95','0.95+']).astype(str)

def attach(D,sim):
 D=D.copy()
 D['filled']=sim['filled'];D['limit']=sim['limit'];D['fill_t']=sim['fill_t']
 D['cancelled']=sim['cancelled'];D['replaced']=sim['replaced']
 D=D.loc[sim['valid']].reset_index(drop=True)
 f=D.filled.to_numpy()
 assert (D.loc[f,'fill_t']>D.loc[f,'t0']).all()
 assert (D.loc[f,'fill_t']<D.loc[f,'tip']).all()
 return D

def maker_cell(D,track,family,label,rule,forward=True,primary=False,log=True):
 D=D.reset_index(drop=True)
 n=len(D)
 if n==0:return dict(posted=0)
 f=D.filled.to_numpy(bool);h=D.hit.to_numpy(float);m=D.mid_prob.to_numpy(float)
 F=D[f].reset_index(drop=True);U=D[~f]
 def avg(x):return float(np.mean(x)) if len(x) else None
 rf=avg(h[f]-m[f]);ru=avg(h[~f]-m[~f])
 fw=avg(f[h==1].astype(float));fl=avg(f[h==0].astype(float))
 out=dict(posted=n,filled=int(f.sum()),unfilled=int((~f).sum()),fill_rate=float(f.mean()),
   games_posted=int(D.game_key.nunique()),dates_posted=int(D.game_date.nunique()),
   cancelled=int(D.cancelled.sum()),replaced=int(D.replaced.sum()),
   no_subsequent_observation=int((D.n_subsequent==0).sum()),
   hit_filled=avg(h[f]),mid_filled=avg(m[f]),hit_unfilled=avg(h[~f]),mid_unfilled=avg(m[~f]),
   residual_filled_pp=100*rf if rf is not None else None,residual_unfilled_pp=100*ru if ru is not None else None,
   adverse_selection_pp=100*(rf-ru) if rf is not None and ru is not None else None,
   winner_fill_rate=fw,loser_fill_rate=fl,winner_loser_fill_ratio=fw/fl if fw is not None and fl not in (None,0) else None)
 kind='strategy' if rule in ('cross','strict') else 'hypothetical_passive'
 extra=dict(fill_rule=rule,posted=n,fill_rate=out['fill_rate'],adverse_selection_pp=out['adverse_selection_pp'],
            winner_loser_fill_ratio=out['winner_loser_fill_ratio'])
 out['maker']=evaluate(F,track,family,label+'|maker_fee',price=F.limit.to_numpy(float),fee=.0175,
    kind=kind,forward=forward,primary=primary,extra=extra,log=log)
 out['zero']=evaluate(F,track,family,label+'|zero_fee',price=F.limit.to_numpy(float),fee=0.,
    kind='hypothetical_passive',forward=forward,primary=False,extra=extra,log=log)
 out['profit_per_posted_order']=float(out['maker'].get('profit',0)/n)
 return out



def track1(s):
 S=seq()
 configs=list(itertools.product(WINDOWS,['bid','bid+0.01','mid'],['tipoff','cancel3c','cancel5c','replace3c','replace5c']))
 mine=[c for i,c in enumerate(configs) if i%14==s]
 out=[]
 ent={w:entries(S,w) for w in WINDOWS}
 for w,pl,g in mine:
  idx=ent[w];base=frame(S,idx)
  for rule in ['cross','strict','touch']:
   D=attach(base,simulate(S,idx,pl,g,rule))
   D['tier']=spread_tier(D.spread);D['band']=ask_band(D.ask)
   cfg=f'{w}|{pl}|{g}|{rule}'
   for scope in ['POOLED']+(['NBA','NFL','NHL','NCAAF','NCAAB'] if g=='tipoff' or pl=='bid' else ['NCAAB']):
    X=D[D.sport!='NCAAB'] if scope=='POOLED' else D[D.sport==scope]
    if not len(X):continue
    periods=[('forward',X[X.is_forward],True)]
    if scope=='POOLED':periods.append(('full',X,False))
    for period,Y,fw in periods:
     Y=Y.reset_index(drop=True)
     fam=f'{scope}|{period}'
     lab=f'{fam}|{cfg}'
     rec=dict(scope=scope,period=period,window=w,placement=pl,guard=g,rule=rule,
       overall=maker_cell(Y,'T1',fam,lab+'|all',rule,forward=fw,primary=(scope=='POOLED' and fw and rule=='cross')))
     if scope=='POOLED' and fw:
      rec['spread_tiers']={k:maker_cell(z,'T1',fam,lab+'|spread '+k,rule,forward=fw) for k,z in Y.groupby('tier')}
      rec['ask_bands']={k:maker_cell(z,'T1',fam,lab+'|ask '+k,rule,forward=fw) for k,z in Y.groupby('band')}
      # Full cross-tab for the primary cancel-at-tipoff configurations.
      if g=='tipoff':
       rec['grid']={f'{a}|{b}':maker_cell(z,'T1',fam,lab+f'|spread {a}|ask {b}',rule,forward=fw)
                    for (a,b),z in Y.groupby(['tier','band'])}
     out.append(rec)
  print('done',w,pl,g,flush=True)
 return dict(cells=out)

def quote_only_bounds(S):
 # First and last two-sided quotes for each contract.
 ok=(S.bid>0)&(S.ask<1)&(S.ask>=S.bid-EPS)
 return ok

def steam_pairs(S,mode):
 ok=quote_only_bounds(S)
 m=(S.tip-S.t)/60
 n=len(S.C)
 if mode=='early_to_late':
  early=ok&(m<=360)&(m>=60)
  late=ok&(m<=60)&(m>0)
 elif mode=='180_to_30':
  early=ok&(m<=180)&(m>90)
  late=ok&(m<=30)&(m>0)
 elif mode=='any_pregame':
  early=ok&(m>0)
  late=ok&(m<=90)&(m>0)
 else:raise ValueError(mode)
 ei=np.flatnonzero(early);li=np.flatnonzero(late)
 # Earliest early quote and earliest late quote: fixed timing, no outcome selection.
 _,u=np.unique(S.cid[ei],return_index=True);ei=ei[u]
 _,u=np.unique(S.cid[li],return_index=True);li=li[u]
 E=pd.DataFrame({'cid':S.cid[ei],'ei':ei})
 L=pd.DataFrame({'cid':S.cid[li],'li':li})
 P=E.merge(L,on='cid')
 P=P[S.t[P.li.to_numpy()]>S.t[P.ei.to_numpy()]].reset_index(drop=True)
 return P.ei.to_numpy(np.int64),P.li.to_numpy(np.int64)

def track3(s):
 S=seq()
 plan={22:('early_to_late','POOLED'),23:('early_to_late','NBA'),24:('early_to_late','NFL'),
       25:('early_to_late','NHL'),26:('early_to_late','NCAAF'),27:('early_to_late','NCAAB'),
       28:('alternate','POOLED')}
 mode,scope=plan[s]
 modes=['180_to_30','any_pregame'] if mode=='alternate' else [mode]
 out=[]
 for mode in modes:
  ei,li=steam_pairs(S,mode)
  D=frame(S,li)
  D['early_mid']=S.mid[ei];D['early_t']=S.t[ei]
  D['delta']=(D.mid_prob-D.early_mid).round(6)
  assert (D.t0>D.early_t).all() and (D.t0<D.tip).all()
  mask=(D.sport!='NCAAB') if scope=='POOLED' else (D.sport==scope)
  mask &= D.ask.ge(.05-EPS)&D.ask.lt(1)
  # Attach sportsbook closing benchmark only as a diagnostic.
  CX=data('sportsbook_sequences.parquet')
  close=CX[CX.benchmark.isin(['event_close','snapshot_last_pregame'])].copy()
  close['pref']=close.benchmark.map({'event_close':0,'snapshot_last_pregame':1})
  close=close.sort_values(['pref','sb_ts']).drop_duplicates(['ticker','side'])
  D=D.merge(close[['ticker','side','sb_fair']],on=['ticker','side'],how='left',validate='many_to_one')

  signals=[]
  for th in [.02,.03,.05]:
   signals.append((f'up>={th:.2f}',D.delta.to_numpy()>=th-EPS,False))
  for th in [.02,.03,.05]:
   signals.append((f'down<=-{th:.2f}|fade_opposite',D.delta.to_numpy()<=-th+EPS,True))
   signals.append((f'down<=-{th:.2f}|buy_same',D.delta.to_numpy()<=-th+EPS,False))
  signals.append(('baseline|all',np.ones(len(D),bool),False))

  for sig,sm,fade in signals:
   sel=np.flatnonzero(mask.to_numpy()&sm)
   jj=li[sel]
   X=frame(S,jj,fade=fade)
   X['delta']=D.delta.to_numpy()[sel]
   X['sb_fair']=D.sb_fair.to_numpy()[sel]
   if fade:X['sb_fair']=1-X.sb_fair
   X=X[(X.ask>=.01)&(X.ask<1)].reset_index()
   jj=jj[X['index'].to_numpy()];X=X.drop(columns='index')
   sims={}
   for pl in ['bid','mid']:
    for rule in ['cross','touch']:
     sims[(pl,rule)]=simulate(S,jj,pl,'tipoff',rule,fade=fade)
   for period,fw in [('forward',True),('full',False)]:
    if period=='full' and scope!='POOLED':continue
    pm=X.is_forward.to_numpy(bool) if fw else np.ones(len(X),bool)
    filters=[('all',np.ones(len(X),bool))]
    if fw:
     filters += [
      ('liquid<=0.02',(X.spread<=.020001).to_numpy()),
      ('ask 0.05-0.50',(X.ask<.5).to_numpy()),
      ('ask 0.50-0.80',((X.ask>=.5)&(X.ask<.8)).to_numpy()),
      ('ask 0.80+', (X.ask>=.8).to_numpy())]
    for filt,fm in filters:
     use=pm&fm
     Y=X.loc[use].reset_index(drop=True)
     fam=f'{scope}|{mode}|{period}'
     lab=f'{fam}|{sig}|{filt}'
     rec=dict(scope=scope,mode=mode,period=period,signal=sig,filter=filt,n=len(Y),
       mean_delta=float(Y.delta.mean()) if len(Y) else None,
       hit_rate=float(Y.hit.mean()) if len(Y) else None,
       mean_mid=float(Y.mid_prob.mean()) if len(Y) else None)
     rec['taker']=evaluate(Y,'T3',fam,lab+'|taker',price=Y.ask.to_numpy(float),fee=.07,forward=fw,
        primary=(fw and filt=='all' and not sig.startswith('baseline')))
     if len(Y):
      logdiag('T3',fam,lab+'|mid_residual',Y,Y.hit-Y.mid_prob,forward=fw)
      Z=Y[Y.sb_fair.notna()].reset_index(drop=True)
      if len(Z):
       rec['sportsbook_close']=dict(n=len(Z),mean_sb=float(Z.sb_fair.mean()),mean_mid=float(Z.mid_prob.mean()),hit=float(Z.hit.mean()))
     for (pl,rule),sim in sims.items():
      sub={k:v[use] for k,v in sim.items()}
      A=attach(Y,sub)
      rec[f'{pl}_{rule}']=maker_cell(A,'T3',fam,lab+f'|maker_{pl}_{rule}',rule,forward=fw)
     out.append(rec)
   print('done',mode,scope,sig,flush=True)

  # Walk-forward selection: each date choose the signal with best prior-date taker ROI.
  if scope=='POOLED':
   X=D[mask].reset_index(drop=True)
   choices=[]
   dates=sorted(X.loc[X.is_forward,'game_date'].unique())
   cand=[(sig,sm[mask.to_numpy()],fade) for sig,sm,fade in signals if not sig.startswith('baseline')]
   # Build per-signal returns.
   returns=[]
   for sig,sm,fade in cand:
    price=np.where(fade,1-X.bid,X.ask);hit=np.where(fade,1-X.hit,X.hit)
    cost=price+.07*price*(1-price)
    returns.append((sm,price,hit,cost))
   picked=[]
   for dt in dates:
    train=(X.game_date<dt).to_numpy()
    best=None
    for k,(sig,sm,fade) in enumerate(cand):
     tr=train&sm
     if tr.sum()<100:continue
     cost=returns[k][3][tr];pay=returns[k][2][tr]
     roi=pay.sum()/cost.sum()-1
     if best is None or roi>best[0]:best=(roi,k)
    if best is None or best[0]<=0:continue
    k=best[1];sig,sm,fade=cand[k]
    te=((X.game_date==dt).to_numpy())&sm
    if not te.any():continue
    train_games=set(X.loc[train,'game_key']);test_games=set(X.loc[te,'game_key'])
    overlap=len(train_games&test_games);assert overlap==0
    FOLDS.append(dict(track='T3',mode=mode,train_max=str(X.loc[train,'game_date'].max()),test_min=dt,game_overlap=overlap,selected=sig))
    Y=X.loc[te].copy()
    Y['price']=returns[k][1][te];Y['pay']=returns[k][2][te];Y['selected_signal']=sig
    picked.append(Y)
   Y=pd.concat(picked,ignore_index=True) if picked else X.iloc[:0].assign(price=[],pay=[])
   rec=dict(scope=scope,mode=mode,period='forward',signal='walk_forward_selected',filter='all',n=len(Y),
      selected_counts=Y.selected_signal.value_counts().to_dict() if len(Y) else {},
      taker=evaluate(Y,'T3',f'{scope}|{mode}|forward',f'{scope}|{mode}|walk_forward_selected|taker',
        price=Y.price.to_numpy(float),pay=Y.pay.to_numpy(float),fee=.07,forward=True,primary=True))
   out.append(rec)
 return dict(cells=out)

import re


def concentration(Y,col):
 if not len(Y):return {}
 z=Y[col].astype('string').fillna('unknown')
 v=z.value_counts()
 share=v/v.sum()
 return dict(unique=int(len(v)),top=[dict(value=str(k),n=int(n),share=float(n/len(Y))) for k,n in v.head(10).items()],
   top1_share=float(share.iloc[0]),top5_share=float(share.iloc[:5].sum()),hhi=float((share**2).sum()))

def taker(Y,track,fam,label,forward=True,primary=False):
 return evaluate(Y,track,fam,label,price=Y.ask.to_numpy(float),fee=.07,forward=forward,primary=primary)

def pocket_sets():
 P=data('pockets.parquet').copy()
 return P

def track2(s):
 P=pocket_sets()
 out={}
 if s in (14,15,16,17):
  sp='NFL' if s in (14,15) else 'NHL'
  X=P[P.sport==sp].copy()
  X['threshold_label']=X.threshold.map(lambda v:f'{int(v)}+ passing yards' if sp=='NFL' else f'opponent +{v:g}')
  X['month']=X.game_date.str[:7]
  X['location']=X.is_home.map({1:'home',0:'away'}).fillna('unknown')
  X['timing_band']=pd.cut(X.minutes_to_tip,[0,15,30,60,90,180,1e9]).astype(str)
  X['prior_band']=pd.cut(X.prior_z if sp=='NFL' else X.prior_hit_rate,
      [-np.inf,0,.5,1,1.5,2,np.inf] if sp=='NFL' else [-np.inf,.6,.8,.9,1.0001]).astype(str)
  dims=['threshold_label','timing_band','prior_band'] if s in (14,16) else ['entity','team','opp','game_date','month','location']
  for cohort,Y in [('primary',X[X.afl10_primary]),('all_pocket_contracts',X)]:
   fw=cohort=='primary'
   fam=f'{sp}|{cohort}'
   rec=dict(overall=taker(Y,'T2',fam,fam+'|all',forward=fw,primary=fw),breakdowns={})
   for dim in dims:
    rec['breakdowns'][dim]={}
    for k,z in Y.groupby(dim,dropna=False):
     rec['breakdowns'][dim][str(k)]=taker(z,'T2',fam,f'{fam}|{dim}={k}',forward=fw)
   if s in (15,17):
    rec['concentration']={dim:concentration(Y,dim) for dim in ['entity','team','opp','game_date','game_key']}
    # Leave-one-group-out stability.
    loo={}
    for dim in ['entity','team','game_date']:
     vals=[]
     for k in Y[dim].astype('string').fillna('unknown').unique():
      z=Y[Y[dim].astype('string').fillna('unknown')!=k]
      c=z.ask+.07*z.ask*(1-z.ask)
      if len(z):vals.append((str(k),ratio(z.hit.to_numpy(float),c.to_numpy(float))))
     if vals:
      vals.sort(key=lambda x:x[1])
      loo[dim]=dict(min_excluded=vals[0][0],min_roi=vals[0][1],max_excluded=vals[-1][0],max_roi=vals[-1][1])
    rec['leave_one_out']=loo
    one=Y.sort_values(['ask','ticker'],ascending=[False,True]).drop_duplicates('game_key')
    rec['one_per_game']=taker(one,'T2',fam,fam+'|one highest ask per game',forward=fw)
   out[fam]=rec
  out['contracts']=X.to_dict('records')
  return out

 if s==18:
  for sp in ['NFL','NHL']:
   X=P[P.sport==sp]
   for cohort,Y in [('primary',X[X.afl10_primary]),('all_pocket_contracts',X)]:
    fw=cohort=='primary';fam=f'{sp}|{cohort}|sportsbook'
    rec={}
    for col in ['sb_close','sb_available','sb_onesided_implied','sb_interpolated','sb_ml_backed']:
     Z=Y[Y[col].notna()].reset_index(drop=True)
     if not len(Z):
      rec[col]=dict(n=0,total=len(Y));continue
     cost=Z.ask+.07*Z.ask*(1-Z.ask)
     rec[col]=dict(n=len(Z),total=len(Y),mean_ask=float(Z.ask.mean()),mean_mid=float(Z.mid_prob.mean()),
       mean_sportsbook=float(Z[col].mean()),hit_rate=float(Z.hit.mean()),
       mean_sb_minus_ask_pp=float(100*(Z[col]-Z.ask).mean()),
       mean_sb_minus_mid_pp=float(100*(Z[col]-Z.mid_prob).mean()),
       n_sb_above_cost=int((Z[col]>cost).sum()),
       kalshi_brier=float(((Z.mid_prob-Z.hit)**2).mean()),sportsbook_brier=float(((Z[col]-Z.hit)**2).mean()),
       result=taker(Z,'T2',fam,fam+'|'+col+'|matched',forward=False))
     logdiag('T2',fam,fam+'|'+col+'|hit minus sportsbook',Z,Z.hit-Z[col],forward=False)
     W=Z[Z[col]>cost].reset_index(drop=True)
     rec[col]['positive_edge_subset']=taker(W,'T2',fam,fam+'|'+col+'|sb above cost',
          forward=fw and col=='sb_available',primary=False)
     if col!='sb_available':
      # Closing and proxy benchmarks are not executable selection signals.
      LEDGER[-1]['kind']='diagnostic'
    out[fam]=rec

  # Supplemental later-December NFL passing contracts with available sportsbook odds.
  C=data('contracts.parquet');E=data('quote_events.parquet')
  SB=data('nfl_passing_sportsbook.parquet')
  H=data('hist_nfl_passing.parquet')
  cc=C[(C.sport=='NFL')&(C.family=='Passing')&(C.side=='yes')].copy()
  rows=[]
  if len(cc):
   ee=E[E.cid.isin(cc.cid)&(E.bid>0)&(E.ask>0)].copy()
   last=ee.sort_values('t').drop_duplicates('cid',keep='last')
   cc=cc.merge(last[['cid','t','bid','ask']],on='cid')
   cc['bid']/=10000.;cc['ask']/=10000.
   sb_dates=set(SB.game_date)
   cc=cc[cc.game_date.isin(sb_dates)]
   for r in cc.itertuples():
    pp=r.ticker.split('-')
    if len(pp)<4:continue
    try:th=float(pp[-1])
    except:continue
    z=SB[(SB.game_date==r.game_date)&((SB.point-(th-.5)).abs()<1e-6)&SB.fair.notna()]
    if not len(z):continue
    code=re.sub(r'\d+$','',pp[2]).lower()
    match=[]
    for name in z.player.dropna().unique():
     w=normwords(name)
     if len(w)>1:
      sh=w[0][0]+w[-1]
      if code.endswith(sh):match.append(name)
    if len(match)!=1:continue
    z=z[z.player==match[0]]
    close=z[z.snapshot==z.snapshot.max()]
    rec=dict(game_date=r.game_date,game_key=r.game_key,sport='NFL',ticker=r.ticker,player=match[0],threshold=th,
       ask=r.ask,bid=r.bid,mid_prob=(r.ask+r.bid)/2,hit=r.hit,sb_close=float(close.fair.median()),sb_books=int(close.bookmaker.nunique()))
    av=z[pd.to_datetime(z.snapshot,utc=True,format='mixed').map(lambda x:x.timestamp())<=r.t]
    rec['sb_available']=float(av[av.snapshot==av.snapshot.max()].fair.median()) if len(av) else np.nan
    rows.append(rec)
  A=pd.DataFrame(rows)
  supp={}
  if len(A):
   for label,Y in [('all',A),('ask 0.85-0.90',A[(A.ask>=.85-EPS)&(A.ask<.90-EPS)])]:
    Y=Y.reset_index(drop=True)
    supp[label]=dict(n=len(Y),games=int(Y.game_key.nunique()),
      mean_ask=float(Y.ask.mean()) if len(Y) else None,mean_mid=float(Y.mid_prob.mean()) if len(Y) else None,
      mean_sb=float(Y.sb_close.mean()) if len(Y) else None,hit_rate=float(Y.hit.mean()) if len(Y) else None,
      available_n=int(Y.sb_available.notna().sum()),
      result=taker(Y,'T2','NFL|supplemental sportsbook','NFL supplemental sportsbook|'+label,forward=False))
   A.to_parquet(OUT/'nfl_supplemental_sportsbook.parquet',index=False)
  out['NFL_supplemental_later_december']=supp
  return out

 if s==19:
  H=data('hist_nfl_passing.parquet').copy()
  H['game_key']='NFL:'+H.game_id.astype(str)
  P0=P[(P.sport=='NFL')&P.afl10_primary]
  weights=P0.threshold.value_counts(normalize=True).sort_index()
  # Pregame-defined primary QB: previous team game's leading passer, with >=3 prior appearances.
  cohorts={
   'pregame_primary_qb':H[H.pregame_primary_qb&(H.n_prior>=3)].copy(),
   'all_qb_with_prior_history':H[(H.n_prior>=3)].copy()}
  for cname,X in cohorts.items():
   X=X.copy()
   X['sd']=X.prior_sd.clip(lower=45,upper=100).fillna(70)
   rec={}
   for season,Y in [('all',X)]+[(str(int(k)),z) for k,z in X.groupby('season')]+[('2020-2025',X[X.season<2026])]:
    Y=Y.reset_index(drop=True)
    if not len(Y):continue
    sr={}
    for th in sorted(set([100.,125.,150.,175.,200.,225.,250.,275.,300.]+list(weights.index))):
     hit=(Y.passing_yards>=th).astype(float).to_numpy()
     sr[str(int(th))]=dict(n=len(Y),games=int(Y.game_key.nunique()),hit_rate=float(hit.mean()))
    # Match the observed pocket's threshold distribution.
    wh=sum(float(w)*(Y.passing_yards>=th).astype(float) for th,w in weights.items())
    sr['pocket_weighted']=dict(n=len(Y),hit_rate=float(np.mean(wh)))
    logdiag('T2','NFL historical',f'{cname}|{season}|pocket-weighted hit minus 0.875',Y,np.asarray(wh)-.875,forward=False)
    # Comparable conditional sample: prior-only normal estimate in the same 0.85-0.90 range.
    parts=[]
    for th in [100.,125.,150.,175.,200.,225.,250.,275.,300.]:
     p=1-stats.norm.cdf((th-.5-Y.prior_mean)/Y.sd)
     z=Y[(p>=.85)&(p<.90)].copy()
     if len(z):
      z['threshold']=th;z['p_prior']=p[z.index];z['hit']=(z.passing_yards>=th).astype(int)
      parts.append(z)
    if parts:
     Z=pd.concat(parts,ignore_index=True)
     # One threshold per player-game: closest prior probability to .875, selected without outcomes.
     Z['_d']=(Z.p_prior-.875).abs()
     Z=Z.sort_values(['_d','threshold']).drop_duplicates(['game_id','pid']).reset_index(drop=True)
     Z['ask']=.875
     sr['conditional_prior_0.85-0.90']=dict(n=len(Z),games=int(Z.game_key.nunique()),hit_rate=float(Z.hit.mean()),
       mean_prior_p=float(Z.p_prior.mean()),
       hypothetical=evaluate(Z,'T2','NFL historical',f'{cname}|{season}|conditional prior 0.85-0.90 at 0.875',
          price=Z.ask.to_numpy(float),fee=.07,kind='diagnostic',forward=False))
    rec[season]=sr
   out[cname]=rec
  G=data('hist_nfl_games.parquet')
  out['nfl_game_sportsbook_context']={str(int(k)):dict(games=len(z),mean_total=float(z.total_line.mean()),
      mean_abs_spread=float(z.spread_line.abs().mean())) for k,z in G[G.season>=2020].groupby('season')}
  out['pocket_threshold_weights']={str(int(k)):float(v) for k,v in weights.items()}
  return out

 if s==20:
  H=data('hist_nhl_spreads.parquet').copy()
  P0=P[(P.sport=='NHL')&P.afl10_primary]
  weights=P0.threshold.value_counts(normalize=True).sort_index()
  # H is the team receiving the positive handicap; opponent wins by more than threshold loses.
  H['opp_ml']=1-H.close_p_ml
  for season,Y in [('all',H)]+[(str(int(k)),z) for k,z in H.groupby('season')]+[('2023-2025',H[H.season<2026])]:
   Y=Y.reset_index(drop=True);rec={}
   for th in [1.5,2.5,3.5]:
    hit=(Y.margin>-th).astype(float).to_numpy()
    rec[f'+{th:g}']=dict(n=len(Y),games=int(Y.game_key.nunique()),hit_rate=float(hit.mean()))
    logdiag('T2','NHL historical',f'{season}|+{th:g}|hit minus 0.875',Y,hit-.875,forward=False)
   wh=sum(float(w)*(Y.margin>-th).astype(float) for th,w in weights.items())
   rec['pocket_weighted']=dict(n=len(Y),hit_rate=float(np.mean(wh)))
   out[season]=rec

  # Walk-forward mapping from closing moneyline to puck-line probability, trained on earlier seasons.
  preds=[]
  for season in sorted(H.season.unique()):
   tr=H[(H.season<season)&H.close_p_ml.notna()]
   te=H[(H.season==season)&H.close_p_ml.notna()]
   if not len(tr) or not len(te):continue
   from sklearn.linear_model import LogisticRegression
   for th in [1.5,2.5]:
    xtr=stats.norm.ppf(np.clip(tr.close_p_ml.to_numpy(),.01,.99)).reshape(-1,1)
    model=LogisticRegression(C=1.,max_iter=500).fit(xtr,(tr.margin>-th).astype(int))
    z=te.copy()
    z['p']=model.predict_proba(stats.norm.ppf(np.clip(z.close_p_ml.to_numpy(),.01,.99)).reshape(-1,1))[:,1]
    z['threshold']=th;z['hit']=(z.margin>-th).astype(int)
    overlap=len(set(tr.game_key)&set(z.game_key));assert overlap==0
    FOLDS.append(dict(track='T2',season=int(season),threshold=th,train_max=str(tr.game_date.max()),test_min=str(z.game_date.min()),game_overlap=overlap))
    preds.append(z)
  Z=pd.concat(preds,ignore_index=True) if preds else H.iloc[:0]
  cond={}
  if len(Z):
   for label,lo,hi in [('0.80-0.85',.80,.85),('0.85-0.90',.85,.90),('0.90-0.95',.90,.95)]:
    for season in ['all']+[str(int(k)) for k in sorted(Z.season.unique())]:
     Y=Z[(Z.p>=lo)&(Z.p<hi)]
     if season!='all':Y=Y[Y.season==int(season)]
     Y=Y.reset_index(drop=True)
     cond[f'{label}|{season}']=dict(n=len(Y),hit_rate=float(Y.hit.mean()) if len(Y) else None,
       mean_p=float(Y.p.mean()) if len(Y) else None,
       hypothetical=evaluate(Y,'T2','NHL historical',f'walk-forward moneyline-implied {label}|{season}|at 0.875',
         price=np.full(len(Y),.875),fee=.07,kind='diagnostic',forward=False))
   # Moneyline buckets, descriptive.
   for th in [1.5,2.5]:
    Y=Z[Z.threshold==th].copy()
    Y['ml_band']=pd.cut(Y.close_p_ml,[0,.3,.4,.5,.6,.7,1]).astype(str)
    out[f'moneyline_buckets_+{th:g}']={str(k):dict(n=len(z),mean_ml=float(z.close_p_ml.mean()),hit_rate=float(z.hit.mean())) for k,z in Y.groupby('ml_band')}
  out['conditional']=cond
  return out

 if s==21:
  Fh=data('hist_fs_legs.parquet').copy()
  Fh=Fh[Fh.hit.isin([0,1])].copy()
  out['fs_legs_note']='fs_legs contains no NFL passing or NHL spread markets; related NFL/NHL sportsbook markets are reported only as context.'
  fsout={}
  for (sp,market,side),X in Fh.groupby(['sport','market','side']):
   for season in ['all']+sorted(X.season.unique()):
    Y=X if season=='all' else X[X.season==season]
    Y=Y[(Y.fair>=.85)&(Y.fair<.90)].reset_index(drop=True)
    if not len(Y):continue
    fsout[f'{sp}|{market}|{side}|{season}']=dict(n=len(Y),games=int(Y.game_key.nunique()),hit_rate=float(Y.hit.mean()),
       mean_fair=float(Y.fair.mean()),mean_price=float(Y.ask.mean()),
       result=evaluate(Y,'T2','fs_legs context',f'{sp}|{market}|{side}|{season}|fair 0.85-0.90',
         price=Y.ask.to_numpy(float),fee=0,kind='diagnostic',forward=False))
  out['fs_legs']=fsout

  # Actual subsequent-fill simulation for the audited contracts.
  S=seq();C=S.C
  key=C.set_index(C.ticker.astype(str)+'|'+C.side.astype(str)).cid
  ex={}
  for sp in ['NFL','NHL']:
   X=P[(P.sport==sp)&P.afl10_primary].copy()
   X['cid']= (X.ticker.astype(str)+'|'+X.side.astype(str)).map(key)
   X=X[X.cid.notna()]
   for w in WINDOWS:
    idx=entries(S,w)
    idx=idx[np.isin(S.cid[idx],X.cid.astype(int).to_numpy())]
    D=frame(S,idx)
    keep=((D.ask>=.85-EPS)&(D.ask<.90-EPS)&(D.spread<=.020001)).to_numpy()
    idx=idx[keep];D=D.loc[keep].reset_index(drop=True)
    for pl in ['bid','mid']:
     for rule in ['cross','touch']:
      A=attach(D,simulate(S,idx,pl,'tipoff',rule))
      lab=f'{sp}|{w}|{pl}|{rule}'
      ex[lab]=maker_cell(A,'T2',f'{sp}|passive pocket',lab,rule,forward=True)
  out['passive_execution']=ex
  return out
 raise ValueError(s)

def normwords(s):
 import unicodedata
 s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
 return [w for w in re.sub('[^a-z ]',' ',s).split() if w not in ('jr','sr','ii','iii','iv')]


RFQ_EDGES=[0,1.1,2,3,5,10,20,50,100,250,np.inf]

def rfq_curve(R):
 rows=[]
 for lo,hi in zip(RFQ_EDGES[:-1],RFQ_EDGES[1:]):
  z=R[(R.posted_mult>=lo)&(R.posted_mult<hi)&R.ratio.notna()&(R.ratio>0)]
  if len(z)>=5:v=float(z.ratio.median());source='empirical'
  elif hi<=5:v=.977;source='AFL-7 anchor'
  elif lo>=250:v=.442;source='AFL-7 anchor'
  else:
   # Interpolate in log space between the two reported anchors.
   mid=math.sqrt(max(lo,1.1)*hi)
   w=(math.log(mid)-math.log(5))/(math.log(250)-math.log(5))
   v=float(.977+np.clip(w,0,1)*(.442-.977));source='interpolated anchors'
  rows.append(dict(lo=lo,hi=hi,n=int(len(z)),ratio=v,source=source))
 return rows

def rfq_ratio(curve,m):
 m=float(m)
 for r in curve:
  if r['lo']<=m<r['hi']:return r['ratio']
 return curve[-1]['ratio']

def fixed_rfq(m):
 # Requested two-point curve; intermediate multipliers use the coarser AFL-6 grouping
 # only as a fallback and are replaced by empirical bands in the main analysis.
 return .977 if m<5 else .442

def payout_dist(p):
 dist=np.array([1.])
 for x in p:
  nd=np.zeros(len(dist)+1)
  nd[:-1]+=dist*x       # success: misses unchanged
  nd[1:]+=dist*(1-x)    # miss
  dist=nd
 return dist

def dabble_ev(p,table):
 p=np.atleast_1d(np.asarray(p,float))
 d=payout_dist(p)
 return float(sum(d[j]*v for j,v in table.items()))

def solve_threshold(fn):
 grid=np.linspace(.001,.999,999)
 vals=np.array([fn(p) for p in grid])
 good=np.flatnonzero(vals>=0)
 if not len(good):return None
 i=int(good[0])
 if i==0:return float(grid[0])
 return float(optimize.brentq(fn,grid[i-1],grid[i]))

def ticket_eval(T,fam,label,paycol='dabble_pay',kind='strategy',forward=True,primary=False):
 if not len(T):
  return evaluate(pd.DataFrame(columns=['game_date','game_key','sport']), 'T4',fam,label,price=[],pay=[],kind=kind,forward=forward)
 T=T.reset_index(drop=True)
 res=evaluate(T,'T4',fam,label,price=np.ones(len(T)),pay=T[paycol].to_numpy(float),kind=kind,forward=forward,primary=primary)
 # Recompute game-clustered uncertainty by distributing each ticket's influence over its games.
 pay=T[paycol].to_numpy(float);r=float(pay.mean()-1)
 scores=collections.defaultdict(float)
 for i,row in T.iterrows():
  gs=row['games_list']
  for g in gs:scores[g]+=(pay[i]-1-r)/len(T)/len(gs)
 G=len(scores)
 if G>=2 and len(T)>=3:
  se=math.sqrt(sum(v*v for v in scores.values())*G/(G-1))
  tg=float(r/se) if se>1e-14 else None
  pg=float(2*stats.t.sf(abs(tg),G-1)) if tg is not None else None
 else:tg=pg=None
 L=LEDGER[-1]
 L['t_game']=tg;L['p_game']=pg;L['games']=G
 L['p_conservative']=max(pg,L['p_date']) if pg is not None and L['p_date'] is not None else None
 if any(bool(x) for x in T.get('contains_shadow',pd.Series(False,index=T.index))):L['shadow']=True
 res.update(t_game=tg,games=G)
 return res

def select_legs(Y,k,col):
 Y=Y[Y[col].notna()].sort_values([col,'ticker'],ascending=[False,True])
 games=set();players=set();rows=[]
 for r in Y.itertuples():
  pk=fullnorm(r.player)
  if r.game_key in games or pk in players:continue
  games.add(r.game_key);players.add(pk);rows.append(r.Index)
  if len(rows)==k:break
 return Y.loc[rows] if len(rows)==k else Y.iloc[:0]

def fullnorm(s):return re.sub('[^a-z0-9]','',str(s).lower())

def build_tickets(X,k,table,col,mode,rfq,selection='highest'):
 rows=[]
 for dt in sorted(X.game_date.unique()):
  Y=X[X.game_date==dt].copy().reset_index(drop=True)
  if mode=='standard_only':
   # Keep legs whose recorded multiplier is standard, or unknown (reported separately).
   Y=Y[Y.dabble_leg_multiplier.isna()|(Y.dabble_leg_multiplier.sub(1).abs()<1e-9)].reset_index(drop=True)
  Z=select_legs(Y,k,col)
  if len(Z)<k:continue
  prior=rfq[rfq.game_date<dt]
  curve=rfq_curve(prior) if len(prior) else rfq_curve(rfq.iloc[:0])
  p=Z[col].to_numpy(float)
  ask=Z.ask.to_numpy(float)
  posted=float(1/np.prod(ask))
  rr=rfq_ratio(curve,posted)
  kal=posted*rr
  hits=Z.hit.to_numpy(int);miss=int(k-hits.sum())
  mult=1.
  if mode=='recorded_adjustments':
   mm=Z.dabble_leg_multiplier.to_numpy(float)
   if not np.isfinite(mm).all():continue
   mult=float(np.prod(mm))
  tab={j:v*mult for j,v in table.items()}
  dev=dabble_ev(p,tab)
  joint=float(np.prod(p))
  rows.append(dict(game_date=dt,game_key=f'ticket:{dt}',sport=str(Z.sport.iloc[0]),
    contains_shadow=bool((Z.sport=='NCAAB').any()),games_list=list(Z.game_key.astype(str)),
    k=k,geometric_p=float(np.exp(np.log(np.clip(p,1e-9,1)).mean())),min_p=float(p.min()),
    dabble_ev=dev,kalshi_ev=joint*kal,kalshi_posted=posted,kalshi_rfq=kal,rfq_ratio=rr,
    dabble_pay=float(tab.get(miss,0.)),kalshi_pay=float(kal if miss==0 else 0.),
    misses=miss,legs=';'.join(Z.ticker.astype(str)),rfq_train_max=str(prior.game_date.max()) if len(prior) else None))
 return pd.DataFrame(rows)

def track4(s):
 cfg=json.load(open(find('dabble_payouts.json')))
 groups={29:[2,3],30:[4,5],31:[6,7],32:[8,9],33:[10,11,12],34:[13,14,15],35:[16]}
 ks=groups[s]
 X=data('dabble_matched.parquet').copy()
 assert (X.decision_t<X.tip).all() and (X.quote_t<X.tip).all()
 # One observation per contract: earliest decision time.
 X=X.sort_values(['decision_t','origin']).drop_duplicates('cid').reset_index(drop=True)
 X['p_kalshi']=np.clip(X.mid_prob,.001,.999)
 X['p_sportsbook']=X.sb_close
 X['p_logged']=X.logged_sb
 X['p_consensus']=np.where(X.sb_available.notna(),np.minimum(X.p_kalshi,X.sb_available),np.nan)
 # Use logged sportsbook values only when explicitly recorded as sportsbook probabilities.
 X['p_sportsbook_available']=X.sb_available.where(X.sb_available.notna(),X.logged_sb)
 X['p_min_available']=np.where(X.p_sportsbook_available.notna(),np.minimum(X.p_kalshi,X.p_sportsbook_available),np.nan)
 RF=data('rfq_fills.parquet').copy()
 fullcurve=rfq_curve(RF)
 dates=sorted(X.game_date.unique())
 warm=min(2,max(0,len(dates)-1))
 forward_dates=dates[warm:]
 out=dict(configs=[],matched=dict(rows=len(X),dates=dates,forward_dates=forward_dates),rfq_curve=fullcurve)

 for k in ks:
  variants=[]
  if str(k) in cfg['all_in']:variants.append(('all_in',{0:float(cfg['all_in'][str(k)])}))
  if str(k) in cfg['hedge']:
   tab={int(j):float(v) for j,v in cfg['hedge'][str(k)].items()}
   variants.append(('hedge',tab))
   if k==16:variants.append(('hedge_7000_anchor',{j:v*.7 for j,v in tab.items()}))
  for name,tab in variants:
   label=f'{name}|{k}'
   def kal_fair(p):
    posted=1/max(p**k,1e-15)
    return rfq_ratio(fullcurve,posted)
   def kal_fixed(p):
    posted=1/max(p**k,1e-15)
    # Use the specified anchors at the corresponding ends; use empirical curve in between.
    if posted<5:return .977
    if posted>=250:return .442
    return rfq_ratio(fullcurve,posted)
   pbe=solve_threshold(lambda p:dabble_ev([p]*k,tab)-1)
   pk=solve_threshold(lambda p:dabble_ev([p]*k,tab)-kal_fixed(p))
   # Compare all-hit payouts directly with a Kalshi combo priced at fair probability.
   # For hedge this compares only the perfect-ticket payout.
   ppay=solve_threshold(lambda p:tab[0]-kal_fixed(p)/(p**k))
   candidates=[v for v in [pbe,pk] if v is not None]
   pstar=max(candidates) if pbe is not None and pk is not None else None
   rec=dict(mode=name,k=k,payouts=tab,p_break_even=pbe,p_beats_kalshi_ev=pk,
      p_all_hit_payout_beats_kalshi=ppay,p_star=pstar,
      kalshi_ratio_at_pstar=kal_fixed(pstar) if pstar is not None else None,
      allowed_by_current_rules=bool((name=='all_in' and k<=12) or (name!='all_in')),
      hedge_only=bool(k>=13))
   # Sensitivity: Kalshi legs bought at a 1% premium over fair probability.
   rec['p_beats_kalshi_if_ask_equals_p']=pk

   clears={}
   for col in ['p_kalshi','p_sportsbook','p_sportsbook_available','p_min_available']:
    Y=X[X[col].notna()]
    Yf=Y[Y.game_date.isin(forward_dates)]
    clears[col]=dict(n=int(len(Y)),n_forward=int(len(Yf)),
      clear_all=int((Y[col]>=pstar).sum()) if pstar is not None else 0,
      clear_forward=int((Yf[col]>=pstar).sum()) if pstar is not None else 0,
      max_p=float(Y[col].max()) if len(Y) else None,
      forward_dates_with_k_clearing_games=0)
    if pstar is not None and len(Yf):
     c=Yf[Yf[col]>=pstar].groupby('game_date').game_key.nunique()
     clears[col]['forward_dates_with_k_clearing_games']=int((c>=k).sum())
   rec['leg_clearance']=clears

   tests={}
   for col in ['p_kalshi','p_sportsbook','p_sportsbook_available','p_min_available']:
    T=build_tickets(X,k,tab,col,'standard',RF)
    for period in ['forward','full']:
     TT=T[T.game_date.isin(forward_dates)].reset_index(drop=True) if len(T) and period=='forward' else T.copy()
     fw=period=='forward'
     # Closing sportsbook values are diagnostic only.
     causal=col!='p_sportsbook'
     fam=f'Dabble|{label}|{col}|{period}'
     if len(TT):
      TT['clears_pstar']=TT.geometric_p>=pstar if pstar is not None else False
      TT['clears_exact']=(TT.dabble_ev>=1)&(TT.dabble_ev>=TT.kalshi_ev)
     else:
      TT=pd.DataFrame(columns=['game_date','game_key','sport','games_list','dabble_pay','kalshi_pay','clears','clears_exact','dabble_ev','kalshi_ev'])
     for gate in ['all_tickets','clears_pstar','clears_exact']:
      Z=TT if gate=='all_tickets' or not len(TT) else TT[TT[gate].astype(bool)]
      Z=Z.reset_index(drop=True)
      kind='strategy' if causal else 'diagnostic'
      dres=ticket_eval(Z,fam,f'{fam}|{gate}|Dabble',kind=kind,forward=fw,primary=(fw and gate=='clears_exact' and col=='p_kalshi'))
      kres=ticket_eval(Z,fam,f'{fam}|{gate}|Kalshi RFQ',paycol='kalshi_pay',kind=kind,forward=fw)
      tests[f'{col}|{period}|{gate}']=dict(tickets=len(Z),dabble=dres,kalshi=kres,
        mean_expected_dabble=float(Z.dabble_ev.mean()) if len(Z) else None,
        mean_expected_kalshi=float(Z.kalshi_ev.mean()) if len(Z) else None,
        geometric_p=[float(v) for v in Z.geometric_p] if len(Z) else [])
   rec['tests']=tests

   # Recorded adjusted multipliers, where every selected leg has a recorded multiplier.
   A=build_tickets(X,k,tab,'p_kalshi','recorded_adjustments',RF)
   if len(A):
    rec['recorded_adjustments']=dict(tickets=len(A),
      dabble=ticket_eval(A,f'Dabble|{label}|adjusted',f'{label}|recorded adjustments|Dabble',forward=False))
   out['configs'].append(rec)
   print('done',label,flush=True)

 # Separate proxy universe: Kalshi player-prop contracts near standard Dabble lines.
 # This is not evidence that Dabble offered these exact legs.
 if True:
  C=data('contracts.parquet');E=data('quote_events.parquet')
  C=C[~C.family.isin(['ML','Spread','Total'])].copy()
  e=E[(E.bid>0)&(E.ask>0)&(E.ask<10000)].copy()
  e=e[e.cid.isin(C.cid)]
  tips=C.set_index('cid').tip
  e['minutes']=(e.cid.map(tips)-e.t)/60
  e=e[(e.minutes>0)&(e.minutes<=180)]
  e['dist']=(e.minutes-60).abs()
  e=e.sort_values(['dist','t']).drop_duplicates('cid')
  B=C.merge(e[['cid','t','bid','ask']],on='cid')
  B['bid']/=10000.;B['ask']/=10000.
  B['mid_prob']=(B.bid+B.ask)/2
  B=B[(B.ask-B.bid<=.030001)&B.mid_prob.between(.40,.80)].copy()
  B['player']=B.ticker.str.split('-').str[2].fillna(B.ticker)
  B['p_kalshi']=np.clip(B.mid_prob,.001,.999)
  B['dabble_leg_multiplier']=np.nan
  # Forward split uses the contract-level chronological split.
  proxy={}
  for k in ks:
   variants=[]
   if str(k) in cfg['all_in']:variants.append(('all_in',{0:float(cfg['all_in'][str(k)])}))
   if str(k) in cfg['hedge']:variants.append(('hedge',{int(j):float(v) for j,v in cfg['hedge'][str(k)].items()}))
   for name,tab in variants:
    for scope in ['POOLED','NCAAB']:
     Y=B[(B.sport!='NCAAB') if scope=='POOLED' else (B.sport=='NCAAB')]
     Y=Y[Y.is_forward].reset_index(drop=True)
     T=build_tickets(Y,k,tab,'p_kalshi','standard',RF)
     if not len(T):
      proxy[f'{name}|{k}|{scope}']=dict(tickets=0);continue
     for gate in ['all_tickets','positive_expected']:
      Z=T if gate=='all_tickets' else T[(T.dabble_ev>1)&(T.dabble_ev>T.kalshi_ev)]
      Z=Z.reset_index(drop=True)
      fam=f'Kalshi-only proxy|{name}|{k}|{scope}'
      proxy[f'{name}|{k}|{scope}|{gate}']=dict(tickets=len(Z),
        dabble=ticket_eval(Z,fam,fam+'|'+gate+'|Dabble',kind='diagnostic',forward=True),
        kalshi=ticket_eval(Z,fam,fam+'|'+gate+'|Kalshi RFQ',paycol='kalshi_pay',kind='diagnostic',forward=True),
        mean_expected_dabble=float(Z.dabble_ev.mean()) if len(Z) else None)
  out['kalshi_only_proxy']=proxy

 if s==35:
  A=data('dabble_actual_results.parquet')
  L=data('dabble_actual_ledger.parquet')
  out['actual_dabble_history']=dict(
   results_n=len(A),results_stake=float(A.stake.sum()),results_payout=float(A.payout.sum()),
   results_roi=float(A.payout.sum()/A.stake.sum()-1) if len(A) and A.stake.sum()>0 else None,
   ledger_legs=len(L),ledger_slips=int(L.slip_id.nunique()),
   ledger_wins=int((L.result=='win').sum()),ledger_losses=int((L.result=='loss').sum()),
   note='Aggregate actual results do not identify every sport; descriptive only.')
 return out

def main():
 global SHARD
 ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=None);a=ap.parse_args()
 SHARD=a.shard if a.shard is not None else int(os.environ.get('AGENT37_SHARD_INDEX','0'))
 start=time.time()
 OUT.mkdir(parents=True,exist_ok=True)
 v=verify_inputs()
 if SHARD<=13:res=track1(SHARD)
 elif SHARD<=21:res=track2(SHARD)
 elif SHARD<=28:res=track3(SHARD)
 elif SHARD<=35:res=track4(SHARD)
 else:raise ValueError(SHARD)
 keys=[(r['track'],r['family'],r['hypothesis']) for r in LEDGER]
 assert len(keys)==len(set(keys)),[k for k,c in collections.Counter(keys).items() if c>1][:10]
 save('result.json',dict(version='AFL-11',shard=SHARD,runtime_seconds=time.time()-start,
   verification=v,folds=FOLDS,results=res,ledger=LEDGER))
 print('finished shard',SHARD,'tests',len(LEDGER),'seconds',round(time.time()-start,1),flush=True)

if __name__=='__main__':main()
