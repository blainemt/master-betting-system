#!/usr/bin/env python3
"""Independent structured full-prefix and score check for Q4 tied events."""
import collections,csv,gzip,json,math
from pathlib import Path
import numpy as np
from scipy.special import gammainc
R=Path('research/model_continuous'); O=R/'round_159'
s={}
with gzip.open(R/'round_153/shot_crosscheck_rows.jsonl.gz','rt') as f:
 for line in f:
  x=json.loads(line); s[(x['gid'],x['period'],x['clock'],x['text'],x['athlete'])]=x['score_value']
old={}
with gzip.open(R/'round_158/corrected_rows.csv.gz','rt') as f:
 for x in csv.DictReader(f):
  if x['bucket']=='Q4_last6': old[(x['gid'],x['pid'],x['market'])]=x
actual=[]
with gzip.open(O/'tie_rows.csv.gz','rt') as f: actual=list(csv.DictReader(f))
assert len(old)==len(actual)
bygame=collections.defaultdict(list)
for x in actual: bygame[x['gid']].append(x)
def sec(t):
 p=t.split(':'); return float(p[-1])+(60*int(p[-2]) if len(p)>1 else 0)
for gid,rr in bygame.items():
 plays=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']; totals=collections.defaultdict(collections.Counter); snapshot=None
 for e in plays:
  if snapshot is not None and (e['p']!=4 or sec(e['c'])!=snapshot): break
  ids=e.get('ath') or []; desc=e.get('x') or ''
  if ids:
   p=str(ids[0])
   if ' makes ' in desc:
    val=s[(gid,e['p'],e['c'],desc,p)]; totals[p]['pts']+=val; totals[p]['tpm']+=val==3
    if ' assists)' in desc and len(ids)>1: totals[str(ids[1])]['ast']+=1
   if e.get('t') in ('Defensive Rebound','Offensive Rebound') and ' rebound' in desc.lower(): totals[p]['reb']+=1
  if snapshot is None and e['p']==4 and 0<sec(e['c'])<=360: snapshot=sec(e['c'])
 assert snapshot is not None
 for x in rr:
  r=old[(gid,x['pid'],x['market'])]; v=totals[x['pid']]; new=sum(v[m] for m in ('pts','reb','ast')) if x['market']=='pra' else v[x['market']]
  assert new==int(x['new']) and int(x['old'])==int(r['current']) and int(x['y'])==int(r['y'])
  k=int(r['threshold']); mu=float(r['pregame_mean']); rem=float(r['remaining']); y=int(r['y'])
  def tail(m,n):return 1. if n<=0 else float(gammainc(n,m))
  def pair(c):return (1.,1.) if c>=k else (min(1.,tail(mu,k)/tail(mu,c)),tail(mu*rem/48,k-c))
  for prefix,c in [('old',int(r['current'])),('new',new)]:
   pi,pc=pair(c); assert abs(float(x[prefix+'_ignore'])-pi)<1e-9 and abs(float(x[prefix+'_clock'])-pc)<1e-9
   def ll(p): p=max(.001,min(.999,p)); return -math.log(p if y else 1-p)
   assert abs(float(x[prefix+'_brier_diff'])-((pc-y)**2-(pi-y)**2))<1e-9
   assert abs(float(x[prefix+'_ll_diff'])-(ll(pc)-ll(pi)))<1e-9
result=json.loads((O/'tie_results.json').read_text()); changed=[x for x in actual if int(x['new'])!=int(x['old'])]
assert len(actual)==result['n'] and len(bygame)==result['n_games'] and len(changed)==result['changed_rows']
assert len({x['gid'] for x in changed})==result['changed_games'] and dict(collections.Counter(x['market'] for x in changed))==result['changed_by_market']
assert sum(int(x['old'])<int(x['threshold'])<=int(x['new']) for x in changed)==result['newly_reached_threshold']
for field,column in [('original_brier_clock_minus_ignore','old_brier_diff'),('alternative_brier_clock_minus_ignore','new_brier_diff'),('original_ll_clock_minus_ignore','old_ll_diff'),('alternative_ll_clock_minus_ignore','new_ll_diff')]: assert abs(math.fsum(float(x[column]) for x in actual)/len(actual)-result[field])<1e-12
clusters=[]
for group in bygame.values(): clusters.append([math.fsum(float(x['new_brier_diff'])-float(x['old_brier_diff']) for x in group),math.fsum(float(x['new_ll_diff'])-float(x['old_ll_diff']) for x in group),len(group)])
a=np.array(clusters); rng=np.random.default_rng(159); draws=[]
# primary script iterates sorted game ids; enforce same RNG index mapping
sorted_groups=[]
for gid in sorted(bygame):
 g=bygame[gid]; sorted_groups.append([math.fsum(float(x['new_brier_diff'])-float(x['old_brier_diff']) for x in g),math.fsum(float(x['new_ll_diff'])-float(x['old_ll_diff']) for x in g),len(g)])
a=np.array(sorted_groups)
for _ in range(2000):
 v=a[rng.integers(0,len(a),size=len(a))].sum(axis=0); draws.append(v[:2]/v[2])
for i,key in enumerate(('game_bootstrap_95_change_brier','game_bootstrap_95_change_ll')): assert np.allclose(np.quantile(np.array(draws)[:,i],[.025,.975]),result[key],atol=1e-12)
(O/'tie_verification.json').write_text(json.dumps({'verified_rows':len(actual),'verified_games':len(bygame),'changed_rows':len(changed),'method':'Independent structured cumulative final tied prefix and incomplete-gamma probability/loss arithmetic for every row; resampled games independently with same seed.'},indent=2)+'\n')
