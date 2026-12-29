#!/usr/bin/env python3
"""Check saved historical replay formulas and independently trace sampled PBP prefixes."""
import collections, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import poisson
root=Path('research/model_continuous')
old=root/'round_125'; out=root/'round_126'
r=pd.read_csv(old/'live_clock_rows.csv.gz',dtype={'gid':str,'pid':str})
d=json.loads((old/'live_clock_results.json').read_text())
y=r.y.to_numpy(); cur=r.current.to_numpy(); k=r.threshold.to_numpy(); mu=r.pregame_mean.to_numpy()
pi=np.where(cur>=k,1.,poisson.sf(k-1,mu)/poisson.sf(cur-1,mu))
pc=np.where(cur>=k,1.,poisson.sf(k-cur-1,mu*r.remaining.to_numpy()/48))
assert np.allclose(pi,r.p_ignore,atol=1e-9,rtol=0) and np.allclose(pc,r.p_clock,atol=1e-9,rtol=0)
ll=lambda p: -y*np.log(np.clip(p,.001,.999))-(1-y)*np.log(1-np.clip(p,.001,.999))
brier=float(np.mean((pc-y)**2-(pi-y)**2)); logloss=float(np.mean(ll(pc)-ll(pi)))
assert len(r)==d['overall']['n'] and r.gid.nunique()==d['overall']['games']
assert abs(brier-d['overall']['brier_clock_minus_ignore'])<1e-10 and abs(logloss-d['overall']['ll_clock_minus_ignore'])<1e-10
assert not r.duplicated(['gid','pid','market','bucket']).any()
assert ((r.current<r.threshold)|(r.y==1)).all()
wide=r.pivot(index=['gid','pid','market'],columns='bucket',values='current')
assert not wide.isna().any().any()
assert ((wide.Q1<=wide.Q2)&(wide.Q2<=wide.Q3)&(wide.Q3<=wide.Q4_last6)).all()
boundary_deviations = {}
for b, minutes in [('Q1',36),('Q2',24),('Q3',12)]:
 q=r[(r.bucket==b)&((r.remaining-minutes).abs()>1e-9)]
 boundary_deviations[b]={'rows':len(q),'games':int(q.gid.nunique()),'max_extra_seconds':float(((q.remaining-minutes)*60).max()) if len(q) else 0.0}
 assert q.empty or ((q.remaining-minutes).between(0,1/60)).all()
assert r.loc[r.bucket=='Q4_last6','remaining'].between(0,6,inclusive='right').all()
# Trace a reproducible sample of player-market snapshots directly to their event prefixes.
sample=r.sample(n=300,random_state=126)
cache={}; failures=[]
for x in sample.itertuples(index=False):
 if x.gid not in cache: cache[x.gid]=json.loads((Path('data/nba_factors/summary_slim')/(x.gid+'.json')).read_text())['plays']
 vals=collections.Counter(); found=False
 for e in cache[x.gid]:
  typ=e.get('t') or ''; txt=e.get('x') or ''; ids=[str(a) for a in (e.get('ath') or [])]
  if ids:
   lower=txt.lower()
   if ' makes ' in txt:
    if ids[0]==x.pid:
     if 'free throw' in lower: vals['pts']+=1
     elif 'three point' in lower or 'three pointer' in lower: vals['pts']+=3; vals['tpm']+=1
     else: vals['pts']+=2
    if ' assists)' in txt and len(ids)>1 and ids[1]==x.pid: vals['ast']+=1
   if ids[0]==x.pid and typ in ('Defensive Rebound','Offensive Rebound') and ' rebound' in lower: vals['reb']+=1
  per=e.get('p'); clock=e.get('c')
  def seconds(s):
   s=str(s)
   return 60*int(s.split(':')[0])+float(s.split(':')[1]) if ':' in s else float(s)
  if (x.bucket in ('Q1','Q2','Q3') and per==int(x.bucket[-1]) and typ=='End Period') or (x.bucket=='Q4_last6' and per==4 and 0<seconds(clock)<=360):
   observed=sum(vals[v] for v in ('pts','reb','ast')) if x.market=='pra' else vals[x.market]
   if observed!=x.current or str(clock)!=str(x.clock): failures.append({'gid':x.gid,'pid':x.pid,'bucket':x.bucket,'market':x.market,'actual':observed,'stored':int(x.current)})
   found=True; break
 if not found: failures.append({'gid':x.gid,'pid':x.pid,'bucket':x.bucket,'missing_prefix':True})
assert not failures, failures[:5]
result={'saved_replay_rows':len(r),'games':int(r.gid.nunique()),'unique_player_game_markets':len(wide),'sampled_source_prefixes':len(sample),'sampled_games':int(sample.gid.nunique()),'end_period_clock_deviations':boundary_deviations,'brier_clock_minus_ignore':brier,'ll_clock_minus_ignore':logloss,'n_ask_reported':d['n_ask'],'checks':'Recomputed paired losses and both probability formulas, tested uniqueness, consistency of four current counts and clock windows, and traced sampled player-market observations to historical source prefixes; exact wall-clock custody and contemporaneous live asks remain unverified.'}
(out/'clock_verification.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
