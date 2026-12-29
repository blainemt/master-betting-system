#!/usr/bin/env python3
"""Frozen historical PBP-prefix paper calibration; no live data or settlements."""
import collections, gzip, json, math, re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import poisson

ROOT=Path('research/model_continuous/round_158')
import os
MODE=os.environ.get('REPLAY_MODE','original')
assert MODE in ('original','corrected')
SAMPLE=set(json.loads(Path('research/model_continuous/round_153/shot_crosscheck.json').read_text())['sample_game_ids'])
assert len(SAMPLE)==40
shots={}
with gzip.open('research/model_continuous/round_153/shot_crosscheck_rows.jsonl.gz','rt') as f:
 for line in f:
  s=json.loads(line); key=(s['gid'],s['period'],s['clock'],s['text'],s['athlete'])
  assert key not in shots and s['match_count']==1 and s['score_value'] in (1,2,3)
  shots[key]=s['score_value']
used_shots=set()

fields=('pts','reb','ast','tpm')
thresholds={'pts':10,'reb':2,'ast':2,'tpm':2,'pra':15}
panel=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','date','min',*fields]].copy()
panel['gid']=panel.gid.astype(str); panel['pid']=panel.pid.astype(str)
panel=panel.dropna(subset=['date','min',*fields]); panel=panel[panel['min']>0]
panel=panel.sort_values(['date','gid','pid'])
hist=collections.defaultdict(lambda: [0,0.,0.,0.,0.,0.])
by_date={d:g for d,g in panel.groupby('date',sort=True)}
files={p.stem:p for p in Path('data/nba_factors/summary_slim').glob('*.json')}
counts=collections.Counter(); rows=[]
def secs(c):
 try:
  if ':' in c:
   a,b=c.split(':'); return 60*int(a)+float(b)
  return float(c)
 except (ValueError,TypeError,AttributeError): return None

def pp(mean,k): return float(poisson.sf(k-1,mean)) if k>0 else 1.

for day,g in by_date.items():
 for gid,box in g.groupby('gid',sort=True):
  if gid not in SAMPLE or gid not in files: continue
  counts['games_matched']+=1
  d=json.loads(files[gid].read_text()); plays=d.get('plays',[])
  if not plays or not any(x.get('t')=='End Game' for x in plays): counts['no_end_game']+=1; continue
  last={}; valid=True
  for e in plays:
   per=e.get('p'); sec=secs(e.get('c'))
   if not isinstance(per,int) or sec is None or sec<0 or sec>(720 if per<=4 else 300): valid=False; break
   if per in last and sec>last[per]+1e-9: valid=False; break
   if last and per<max(last): valid=False; break
   last[per]=sec
  if not valid: counts['bad_clock_order']+=1; continue
  snaps={}; cur=collections.defaultdict(lambda: [0,0,0,0]);
  for e in plays:
   per=e['p']; text=e.get('x') or ''; typ=e.get('t') or ''; ids=e.get('ath') or []
   if ids:
    pid=str(ids[0])
    if ' makes ' in text:
     key=(gid,per,e.get('c'),text,pid)
     assert key in shots and key not in used_shots
     used_shots.add(key)
     value=1 if 'free throw' in text.lower() else 3 if ('three point' in text.lower() or 'three pointer' in text.lower()) else 2
     if MODE=='corrected': value=shots[key]
     cur[pid][0]+=value
     cur[pid][3]+=int(value==3)
     if ' assists)' in text and len(ids)>=2: cur[str(ids[1])][2]+=1
    if typ in ('Defensive Rebound','Offensive Rebound') and ' rebound' in text.lower(): cur[pid][1]+=1
   key=None
   if per in (1,2,3) and typ=='End Period': key=f'Q{per}'
   elif per==4 and 0<secs(e['c'])<=360 and 'Q4_last6' not in snaps: key='Q4_last6'
   if key and key not in snaps:
    remaining=(4-per)*12+secs(e['c'])/60
    snaps[key]=(remaining,{pid:tuple(v) for pid,v in cur.items()},e['c'])
  if not all(k in snaps for k in ('Q1','Q2','Q3','Q4_last6')): counts['missing_snapshot']+=1; continue
  if box.pid.duplicated().any(): counts['duplicate_player']+=1; continue
  counts['games_with_prefixes']+=1
  for b in box.itertuples(index=False):
   h=hist[b.pid]; n=h[0]
   if n<5: counts['player_prior_lt5']+=1; continue
   # Final player-stat reconciliation is market-specific, fixed in preregistration.
   final=tuple(int(getattr(b,f)) for f in fields); parsed=tuple(cur[b.pid])
   for market,k in thresholds.items():
    indexes=(0,1,2) if market=='pra' else (fields.index(market),)
    if any(final[j]!=parsed[j] for j in indexes): counts[f'mismatch_{market}']+=1; continue
    mean=sum(h[j+2] for j in indexes)/n
    if mean<=0: counts[f'zero_prior_{market}']+=1; continue
    y=int(sum(final[j] for j in indexes)>=k)
    for bucket,(remaining,snapshot,clock) in snaps.items():
     current=sum(snapshot.get(b.pid,(0,0,0,0))[j] for j in indexes)
     if current>=k: pi=pc=1.
     else:
      denominator=pp(mean,current)
      if denominator<=0: counts['numerical_denominator']+=1; continue
      pi=min(1.,pp(mean,k)/denominator)
      pc=pp(mean*remaining/48.,k-current)
     rows.append((gid,b.pid,str(day),market,bucket,clock,remaining,current,k,n,mean,pi,pc,y))
 # Only after all games on this date, add this date's player game records to history.
 for b in g.itertuples(index=False):
  h=hist[b.pid]; h[0]+=1; h[1]+=b.min
  for j,f in enumerate(fields): h[j+2]+=getattr(b,f)

columns=['gid','pid','date','market','bucket','clock','remaining','current','threshold','prior_games','pregame_mean','p_ignore','p_clock','y']
r=pd.DataFrame(rows,columns=columns)
if not len(r): raise SystemExit('No valid reconstructed snapshots')
assert (r[['p_ignore','p_clock']].to_numpy()>=0).all() and (r[['p_ignore','p_clock']].to_numpy()<=1).all()
with gzip.open(ROOT/(MODE+'_rows.csv.gz'),'wt') as f:r.to_csv(f,index=False,float_format='%.12g')
y=r.y.to_numpy(); pi=r.p_ignore.to_numpy(); pc=r.p_clock.to_numpy()
def ll(p):
 p=np.clip(p,.001,.999); return -y*np.log(p)-(1-y)*np.log(1-p)
r['bd']=(pc-y)**2-(pi-y)**2; r['ld']=ll(pc)-ll(pi)
def metrics(v):
 if not len(v): return {'n':0,'games':0}
 return {'n':len(v),'games':int(v.gid.nunique()),'hits':int(v.y.sum()),'brier_clock_minus_ignore':float(v.bd.mean()),'ll_clock_minus_ignore':float(v.ld.mean()),'mean_ignore':float(v.p_ignore.mean()),'mean_clock':float(v.p_clock.mean())}
cluster=r.groupby('gid')[['bd','ld']].agg(['sum','count']); bs=cluster[('bd','sum')].to_numpy(); ls=cluster[('ld','sum')].to_numpy(); ns=cluster[('bd','count')].to_numpy(); rng=np.random.default_rng(158); draws=np.empty((2000,2))
for i in range(len(draws)):
 idx=rng.integers(0,len(ns),size=len(ns)); draws[i]=[bs[idx].sum()/ns[idx].sum(),ls[idx].sum()/ns[idx].sum()]
summary={'status':'scored_exposed_historical_pbp_replay','data_notice':'Historical reconstructed event-order prefixes, no authenticated wall-clock receipts, no timestamped Kalshi ask, conditional on eventual positive-minute box appearance; no on-floor state, fixed Poisson, no tuning. Per-game player-stat reconciliation uses full game.', 'n_ask':0,'matched_shots_used':len(used_shots),'matched_shots_available':len(shots),'counts':dict(counts),'overall':metrics(r),'game_clustered_95_ci':{'brier_clock_minus_ignore':np.quantile(draws[:,0],[.025,.975]).tolist(),'ll_clock_minus_ignore':np.quantile(draws[:,1],[.025,.975]).tolist()},'by_market':{m:metrics(v) for m,v in r.groupby('market')},'by_clock_bucket':{m:metrics(v) for m,v in r.groupby('bucket')},'fox_style':metrics(r[(r.current==0)&(r.p_ignore>=.8)]),'other_sports':{'nfl':0,'nhl':0,'cbb':0,'cfb':0},'rows_path':str(ROOT/(MODE+'_rows.csv.gz'))}
(ROOT/(MODE+'_results.json')).write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n'); print(json.dumps(summary,indent=2,sort_keys=True))
