#!/usr/bin/env python3
"""Frozen historical PBP-prefix paper calibration; no live data or settlements."""
import collections, gzip, json, math, re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import poisson

ROOT=Path('research/model_continuous/round_151')
saved=pd.read_csv('research/model_continuous/round_125/live_clock_rows.csv.gz',dtype={'gid':str,'pid':str})
universe=set(saved.gid)
selection=[]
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
  if gid not in files or gid not in universe: continue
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
     if 'free throw' in text.lower(): cur[pid][0]+=1
     elif 'three point' in text.lower() or 'three pointer' in text.lower(): cur[pid][0]+=3; cur[pid][3]+=1
     else: cur[pid][0]+=2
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
    mean=sum(h[j+2] for j in indexes)/n
    if mean<=0: counts[f'zero_prior_{market}']+=1; continue
    y=int(sum(final[j] for j in indexes)>=k)
    excluded=any(final[j]!=parsed[j] for j in indexes)
    selection.append((gid,b.pid,market,int(excluded),y,pp(mean,k)))
    if excluded: continue
 # Only after all games on this date, add this date's player game records to history.
 for b in g.itertuples(index=False):
  h=hist[b.pid]; h[0]+=1; h[1]+=b.min
  for j,f in enumerate(fields): h[j+2]+=getattr(b,f)


a=pd.DataFrame(selection,columns=['gid','pid','market','excluded','y','pregame_p'])
assert not a.duplicated(['gid','pid','market']).any()
a.to_csv(ROOT/'reconciliation_rows.csv.gz',index=False,compression='gzip',float_format='%.12g')
q=saved[saved.bucket=='Q1']
assert not q.duplicated(['gid','pid','market']).any()
inc=a[a.excluded==0]
merged=inc.merge(q,on=['gid','pid','market'],how='outer',indicator=True,suffixes=('_reconstructed','_saved'))
assert (merged['_merge']=='both').all()
assert (merged.y_reconstructed==merged.y_saved).all()
assert np.allclose(merged.pregame_p, poisson.sf(merged.threshold-1,merged.pregame_mean),atol=1e-10,rtol=0)
result={'description':'Historical exposed unpriced reconciliation-selection diagnostic. All source players had positive final minutes; scores are box outcomes. No Nov 29 live ticket settlements.','universe_games':len(universe),'included_keys_verified':len(inc),'verification':'All included player-game-market keys, final box hits and pregame Poisson probabilities independently matched saved Q1 replay rows.','groups':{}}
for (m,e),g in a.groupby(['market','excluded']):
 result['groups'][m+('_excluded' if e else '_included')]={'n':len(g),'games':int(g.gid.nunique()),'hits':int(g.y.sum()),'mean_prior_p':float(g.pregame_p.mean())}
(ROOT/'reconciliation_selection.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2,sort_keys=True))
