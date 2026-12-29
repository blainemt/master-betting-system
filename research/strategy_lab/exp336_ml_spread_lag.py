#!/usr/bin/env python3
"""Exp 336: Kalshi moneyline shock -> stale alternate spreads. Paper only.
Reads local data; optional public unauthenticated GET for missing settlements.
Writes only its own result files and scratch."""
import os, json, glob, hashlib, math, re, sys, time, urllib.request, urllib.parse
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import norm

ROOT=Path('/workspace/master-betting')
SL=ROOT/'research/strategy_lab'
SPEC=SL/'exp336_ml_spread_lag_spec.json'
LOCK=SL/'exp336_ml_spread_lag_SHA256.txt'
OUT=SL/'exp336_ml_spread_lag_results.json'
W=Path('/workspace/sl_cycle_20261226_1819')
h=hashlib.sha256(SPEC.read_bytes()).hexdigest()
assert h==LOCK.read_text().split()[0], 'spec hash mismatch'
S=json.loads(SPEC.read_text())
SIG={'NBA':13.5,'NCAAB':11.5,'NHL':2.3,'NFL':13.5}

def fee(p):
 p=np.asarray(p,dtype=float)
 return np.ceil(np.round(0.07*p*(1-p)*100,10))/100

def load():
 cols=['snapshot_ts_utc','sport','series','market_type','game_key','ticker','line','game_start_utc','game_date_pt','pregame','bid','ask','ask_valid','mid','side']
 parts=[]
 for f in sorted(glob.glob(str(ROOT/'research/model_continuous/quote_time_log/log/snap_*.parquet'))):
  d=pq.read_table(f,columns=cols).to_pandas()
  d=d[d.market_type.isin(['moneyline','spread']) & d.sport.isin(list(SIG))]
  d=d[(d.game_date_pt.astype(str)>=S['data']['train'][0]) & (d.game_date_pt.astype(str)<=S['data']['oos'][1])]
  parts.append(d)
 d=pd.concat(parts,ignore_index=True)
 d['side']=d.side.astype(str).str.lower()
 d['ts']=pd.to_datetime(d.snapshot_ts_utc,utc=True,format='mixed')
 d['start']=pd.to_datetime(d.game_start_utc,utc=True,format='mixed')
 d['date']=d.game_date_pt.astype(str)
 n0=len(d)
 pre=d.pregame.fillna(False).astype(bool)&(d.ts<d.start)
 post=int((~pre).sum())
 d=d[pre & ~d.ticker.str.contains('PROT',case=False)].copy()
 valid=d.ask_valid.fillna(False).astype(bool)&(d.bid>0)&(d.ask<1)&(d.ask>=d.bid)&((d.ask-d.bid)<=.050000001)
 d=d[valid].copy()
 d['mid']=(d.bid+d.ask)/2
 d=d.drop_duplicates(['ts','ticker','side'])
 return d,dict(rows_loaded=n0,post_tip_dropped=post,valid_rows=len(d))

def build(d):
 ml=d[(d.market_type=='moneyline')&(d.side=='yes')].copy()
 ml['tm']=ml.ticker.str.split('-').str[-1]
 teams={g:sorted(set(v)) for g,v in ml.groupby('game_key').tm}
 teams={g:v for g,v in teams.items() if len(v)==2}
 ml=ml[ml.game_key.isin(teams)].copy()
 ml['canon']=ml.game_key.map({g:v[0] for g,v in teams.items()})
 ml['pc']=np.where(ml.tm==ml.canon,ml.mid,1-ml.mid)
 cons=ml.groupby(['game_key','ts'],as_index=False).pc.mean().sort_values(['game_key','ts'])
 # Reference snapshots are based on all valid game snapshots.
 snaps=d[['game_key','ts']].drop_duplicates().sort_values(['game_key','ts'])
 refs=[]
 for g,z in snaps.groupby('game_key',sort=False):
  t=z.ts.astype('int64').to_numpy()
  # datetime resolution may differ; convert explicitly
  t=z.ts.dt.as_unit('ns').astype('int64').to_numpy()
  idx=np.searchsorted(t,t-30*60*10**9,side='right')-1
  ok=idx>=0
  ii=np.maximum(idx,0)
  ok &= (t-t[ii])<=120*60*10**9
  if ok.any():
   refs.append(pd.DataFrame({'game_key':g,'ts':z.ts.to_numpy()[ok],'ref_ts':z.ts.to_numpy()[ii[ok]]}))
 ref=pd.concat(refs,ignore_index=True)
 ref['ts']=pd.to_datetime(ref.ts,utc=True); ref['ref_ts']=pd.to_datetime(ref.ref_ts,utc=True)
 sp=d[d.market_type=='spread'].copy()
 sp=sp[sp.game_key.isin(teams)&sp.line.notna()].copy()
 sp=sp[np.isclose(sp.line%1,.5)].copy()
 mapping={}
 for g,tk in sp[['game_key','ticker']].drop_duplicates().itertuples(index=False):
  suf=tk.split('-')[-1]
  for tm in teams[g]:
   if suf.startswith(tm) and suf[len(tm):].isdigit():
    mapping[tk]=tm
    break
 sp['tm']=sp.ticker.map(mapping)
 sp=sp[sp.tm.notna()].copy()
 sp=sp.merge(ref,on=['game_key','ts'],how='inner')
 sp=sp.merge(cons,on=['game_key','ts'],how='inner')
 prevml=cons.rename(columns={'ts':'ref_ts','pc':'pc0'})
 sp=sp.merge(prevml,on=['game_key','ref_ts'],how='inner')
 prev=d[d.market_type=='spread'][['ticker','side','ts','mid']].rename(columns={'ts':'ref_ts','mid':'mid0'})
 sp=sp.merge(prev,on=['ticker','side','ref_ts'],how='inner')
 canon=sp.game_key.map({g:v[0] for g,v in teams.items()})
 same=sp.tm==canon
 p1=np.where(same,sp.pc,1-sp.pc); p0=np.where(same,sp.pc0,1-sp.pc0)
 sig=sp.sport.map(SIG).to_numpy(float)
 def mapped(p):
  mu=sig*norm.ppf(np.clip(p,.02,.98))
  return 1-norm.cdf((sp.line.to_numpy(float)-mu)/sig)
 m1=mapped(p1); m0=mapped(p0)
 no=(sp.side=='no').to_numpy()
 sp['ml_change']=np.where(no,p0-p1,p1-p0)
 sp['x']=np.where(no,m0-m1,m1-m0)
 sp['y_change']=sp.mid-sp.mid0
 sp=sp.sort_values(['ts','ticker','side']).reset_index(drop=True)
 # Fit using YES rows only to avoid duplicating mirrored observations.
 fit=sp[sp.side=='yes'].copy()
 fit['xx']=fit.x**2; fit['xy']=fit.x*fit.y_change
 daily=fit.groupby(['sport','date']).agg(xx=('xx','sum'),xy=('xy','sum'),n=('x','size'))
 dates=sorted(d.date.unique())
 betas={}
 for sport in SIG:
  xx=xy=0.; n=0
  for date in dates:
   b=1.
   if n>=100 and xx>0: b=float(np.clip(xy/xx,.25,1.5))
   betas[(sport,date)]=b
   if (sport,date) in daily.index:
    r=daily.loc[(sport,date)]
    xx+=float(r.xx); xy+=float(r.xy); n+=int(r.n)
 sp['beta']=[betas[(a,b)] for a,b in zip(sp.sport,sp.date)]
 sp['residual']=sp.beta*sp.x-sp.y_change
 sp['fair']=np.clip(sp.mid+sp.residual,.01,.99)
 sp['fee']=fee(sp.ask)
 sp['edge']=sp.fair-sp.ask-sp.fee
 return sp,betas

def select(sp,side,lo,hi,mlth=.03,lag=.02):
 z=sp[(sp.side==side)&(sp.ask>=lo-1e-9)&(sp.ask<=hi+1e-9)&(sp.ml_change>=mlth-1e-9)&(sp.residual>=lag-1e-9)&(sp.edge>=-1e-9)]
 z=z.sort_values(['ts','edge','ticker'],ascending=[True,False,True])
 return z.drop_duplicates('game_key',keep='first').copy()

def delayed(sel,lookup):
 rows=[]
 for r in sel.itertuples(index=False):
  z=lookup.get((r.ticker,r.side))
  if z is None: continue
  # Next observed valid quote; spec says next snapshot. Handled below using all snapshots.
  pass

def main():
 d,hy=load()
 print('loaded',hy,flush=True)
 sp,betas=build(d)
 print('transitions',len(sp),flush=True)

 # Delayed execution uses the immediately following recorded snapshot for the game,
 # including snapshots where the target quote is invalid.
 rawparts=[]
 cols=['snapshot_ts_utc','game_key','ticker','side','bid','ask','ask_valid','game_start_utc','game_date_pt','pregame','market_type','sport']
 for f in sorted(glob.glob(str(ROOT/'research/model_continuous/quote_time_log/log/snap_*.parquet'))):
  a=pq.read_table(f,columns=cols).to_pandas()
  a=a[(a.market_type=='spread')&a.sport.isin(list(SIG))&(a.game_date_pt.astype(str)<=S['data']['oos'][1])]
  rawparts.append(a)
 raw=pd.concat(rawparts,ignore_index=True)
 raw['side']=raw.side.str.lower()
 raw['ts']=pd.to_datetime(raw.snapshot_ts_utc,utc=True,format='mixed')
 raw['start']=pd.to_datetime(raw.game_start_utc,utc=True,format='mixed')
 raw=raw[raw.pregame.fillna(False).astype(bool)&(raw.ts<raw.start)]
 game_times={g:np.array(sorted(z.ts.unique())) for g,z in raw.groupby('game_key')}
 selected={}
 for side in ['yes','no']:
  selected[('primary',side)]=select(sp,side,.20,.90)
  selected[('cheap',side)]=select(sp,side,.10,.35)
 needed=set()
 for v in selected.values(): needed.update(zip(v.ticker,v.side))
 raw=raw[[k in needed for k in zip(raw.ticker,raw.side)]]
 lookup={(r.ticker,r.side,r.ts):r for r in raw.itertuples(index=False)}

 def delay(sel):
  rows=[]
  for r in sel.to_dict('records'):
   ts=game_times.get(r['game_key'],[])
   future=[pd.Timestamp(t) for t in ts if pd.Timestamp(t)>r['ts']]
   if not future: continue
   nt=future[0]
   if nt.tzinfo is None: nt=nt.tz_localize('UTC')
   if (nt-r['ts'])>pd.Timedelta(minutes=60): continue
   q=lookup.get((r['ticker'],r['side'],nt))
   if q is None or not bool(q.ask_valid): continue
   if not (0<q.bid<=q.ask<1 and q.ask-q.bid<=.050000001 and .20<=q.ask<=.90): continue
   f=float(fee(q.ask))
   if r['fair']-q.ask-f< -1e-9: continue
   r.update(ts=nt,ask=float(q.ask),bid=float(q.bid),mid=float((q.ask+q.bid)/2),fee=f)
   rows.append(r)
  return pd.DataFrame(rows,columns=sel.columns)

 cells={}
 for i,side in enumerate(['yes','no']):
  cells[f'C0{i+1}']=selected[('primary',side)]
  cells[f'C0{i+3}']=delay(selected[('primary',side)])
  cells[f'C0{i+5}']=selected[('cheap',side)]
 specs={}
 k=0
 for side in ['yes','no']:
  for mt in [.02,.03,.04]:
   for lag in [.01,.03]:
    k+=1
    specs[f'S{k:02d}_{side}_ml{int(mt*100)}_lag{int(lag*100)}']=select(sp,side,.20,.90,mt,lag)

 allsel=pd.concat(list(cells.values())+list(specs.values()),ignore_index=True)
 tickers=sorted(set(allsel.ticker))
 print('selected unique tickers',len(tickers),flush=True)
 outcomes=defaultdict(set); other=defaultdict(set)
 def add(r,require_final=True):
  tk=r.get('ticker')
  if tk not in ticker_set:return
  st=r.get('status'); result=r.get('result')
  if result in ('yes','no') and (not require_final or st in ('finalized','settled')):
   outcomes[tk].add(result)
  elif result=='scalar' or st in ('void','void_scalar'):
   other[tk].add('void_scalar')
  elif st=='determined':
   other[tk].add('determined')
 ticker_set=set(tickers)
 def readjl(p):
  if not Path(p).exists():return
  with open(p) as f:
   for l in f:
    try:r=json.loads(l)
    except Exception:continue
    if isinstance(r,dict):yield r
 for p in [ROOT/'research/forward_tracker/results.jsonl',SL/'chalk_capture/data/settled.jsonl']:
  for r in readjl(p):add(r,True)
 for r in readjl(SL/'pools/results_public_cache.jsonl'):add(r,False)
 for r in readjl(ROOT/'research/bugs/settle_status_cache.jsonl'):add(r,True)

 fetchpath=W/'exp336_public_settlements.jsonl'
 cached={r['ticker']:r for r in readjl(fetchpath)}
 missing=[t for t in tickers if not outcomes[t] and not other[t] and t not in cached]
 fetch_errors=[]
 for i in range(0,len(missing),80):
  batch=missing[i:i+80]
  url='https://api.elections.kalshi.com/trade-api/v2/markets?'+urllib.parse.urlencode({'tickers':','.join(batch),'limit':1000})
  try:
   req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'})
   with urllib.request.urlopen(req,timeout=30) as resp: data=json.load(resp)
   found={m['ticker']:m for m in data.get('markets',[])}
   with fetchpath.open('a') as f:
    for t in batch:
     m=found.get(t,{})
     r=dict(ticker=t,status=m.get('status','not_found'),result=m.get('result'))
     cached[t]=r; f.write(json.dumps(r)+'\n')
  except Exception as e:
   fetch_errors.append(str(e)[:200])
  time.sleep(.15)
 for r in cached.values():add(r,True)
 hy['public_fetch_requested']=len(missing); hy['public_fetch_errors']=fetch_errors

 closes={}
 for key,z in d[d.market_type=='spread'].sort_values('ts').groupby(['ticker','side'],sort=False):
  if key in needed or key[0] in ticker_set:
   closes[key]=(z.ts.iloc[-1],float(z.mid.iloc[-1]))

 def grade(z):
  rows=[]; c=Counter()
  for r in z.to_dict('records'):
   t=r['ticker']; o=outcomes.get(t,set())
   if len(o)>1 or (o and 'void_scalar' in other[t]):
    c['conflict']+=1;continue
   if not o:
    if 'void_scalar' in other[t]:c['void_scalar']+=1
    elif 'determined' in other[t]:c['determined']+=1
    else:c['unsettled_or_unknown']+=1
    continue
   result=next(iter(o))
   y=int(result==r['side'])
   cost=float(r['ask']+r['fee'])
   cl=closes.get((t,r['side']))
   clv=float(cl[1]-cost) if cl is not None and cl[0]>r['ts'] else np.nan
   rows.append(dict(date=r['date'],game=r['game_key'],sport=r['sport'],ticker=t,side=r['side'],ts=str(r['ts']),ask=float(r['ask']),fee=float(r['fee']),cost=cost,y=y,profit=y-cost,clv=clv,fair=float(r['fair']),ml_change=float(r['ml_change']),residual=float(r['residual'])))
  return pd.DataFrame(rows),dict(c)

 rng=np.random.default_rng(S['statistics']['seed'])
 B=S['statistics']['bootstrap']
 def boot(z,cluster,metric):
  if metric=='roi': num=z.profit.to_numpy(float); den=z.cost.to_numpy(float)
  else: num=z.clv.to_numpy(float); den=np.ones(len(z))
  a=pd.DataFrame({'c':z[cluster].to_numpy(),'n':num,'d':den}).groupby('c')[['n','d']].sum()
  n=a.n.to_numpy(); dd=a.d.to_numpy(); m=len(a)
  obs=float(n.sum()/dd.sum())
  if m<2:return dict(ci95=[None,None],p=1.)
  vals=np.empty(B)
  for j in range(0,B,250):
   b=min(250,B-j)
   idx=rng.integers(0,m,size=(b,m))
   vals[j:j+b]=n[idx].sum(axis=1)/dd[idx].sum(axis=1)
  p=(1+np.sum(np.abs(vals-obs)>=abs(obs)-1e-15))/(B+1)
  return dict(ci95=[float(np.percentile(vals,2.5)),float(np.percentile(vals,97.5))],p=float(p))

 def stats(z,metric='roi'):
  if len(z)==0:return dict(n=0,p=1.)
  z=z.copy()
  if metric=='clv':z=z[z.clv.notna()]
  if len(z)==0:return dict(n=0,p=1.)
  da=boot(z,'date',metric); ga=boot(z,'game',metric)
  out=dict(n=int(len(z)),n_days=int(z.date.nunique()),n_games=int(z.game.nunique()),
   cost_usd=round(float(z.cost.sum()),4),profit_usd=round(float(z.profit.sum()),4),
   hit_rate=float(z.y.mean()),mean_ask=float(z.ask.mean()),
   roi=float(z.profit.sum()/z.cost.sum()),
   date_ci95=da['ci95'],game_ci95=ga['ci95'],p_date=da['p'],p_game=ga['p'],p=max(da['p'],ga['p']))
  if metric=='clv':out['net_clv']=float(z.clv.mean())
  return out

 results={}; graded={}
 def split(z,which):
  if len(z)==0:return z
  a,b=S['data'][which]
  return z[(z.date>=a)&(z.date<=b)]
 for name,z in {**cells,**specs}.items():
  g,c=grade(z)
  graded[name]=g
  if len(g):
   tr=split(g,'train'); oo=split(g,'oos')
  else:tr=oo=g
  results[name]=dict(selected=int(len(z)),excluded=c,train=stats(tr),oos=stats(oo))
  print(name,results[name]['oos'],flush=True)

 for name,base in [('C07','C01'),('C08','C02')]:
  g=graded[base]
  if len(g):
   results[name]=dict(base=base,train=stats(split(g,'train'),'clv'),oos=stats(split(g,'oos'),'clv'))
  else:results[name]=dict(base=base,train=dict(n=0,p=1.),oos=dict(n=0,p=1.))

 names=sorted([f'C{i:02d}' for i in range(1,9)])+list(specs)
 p=np.array([results[n]['oos'].get('p',1.) for n in names])
 m=len(p); order=np.argsort(p)
 bh=np.empty(m); prev=1.
 for rank in range(m-1,-1,-1):
  i=order[rank];prev=min(prev,p[i]*m/(rank+1));bh[i]=prev
 hol=np.empty(m);prev=0.
 for rank,i in enumerate(order):
  prev=max(prev,(m-rank)*p[i]);hol[i]=min(1.,prev)
 for j,n in enumerate(names):
  results[n]['oos']['bh_q']=float(bh[j]);results[n]['oos']['holm_p']=float(hol[j])

 bysport={}
 for n in ['C01','C02']:
  g=graded[n];bysport[n]={}
  if len(g):
   oo=split(g,'oos')
   for sport,z in oo.groupby('sport'):
    bysport[n][sport]=dict(n=int(len(z)),n_days=int(z.date.nunique()),cost_usd=round(float(z.cost.sum()),4),profit_usd=round(float(z.profit.sum()),4),roi=float(z.profit.sum()/z.cost.sum()))

 curve=[results[n]['oos'] for n in specs if results[n]['oos']['n']>0]
 pos=sum(r['roi']>0 for r in curve)
 sig=sum(r['date_ci95'][0] is not None and r['date_ci95'][0]>0 for r in curve)
 curve_summary=dict(computable=len(curve),positive=int(pos),positive_fraction=pos/len(curve) if curve else 0,
  ci_above_zero=int(sig),ci_above_zero_fraction=sig/len(curve) if curve else 0,
  min_roi=min((r['roi'] for r in curve),default=None),max_roi=max((r['roi'] for r in curve),default=None))
 curve_summary['pass']=bool(curve and pos/len(curve)>=.75 and sig/len(curve)>=.25)

 # Save selected graded trades to scratch for independent verification.
 pd.concat([g.assign(cell=n) for n,g in graded.items() if len(g)],ignore_index=True).to_csv(W/'exp336_graded.csv',index=False)
 out=dict(exp=336,spec_sha256=h,hygiene=hy,transitions=int(len(sp)),
  betas={f'{a}|{b}':v for (a,b),v in betas.items()},results=results,descriptive_oos_by_sport=bysport,spec_curve=curve_summary,n_cells=m)
 OUT.write_text(json.dumps(out,indent=2)+'\n')
 print('saved',OUT,flush=True)

if __name__=='__main__':main()
