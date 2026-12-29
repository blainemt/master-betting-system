#!/usr/bin/env python3
"""Fixed Q4 same-clock prefix sensitivity on round 158's corrected replay."""
import collections, csv, gzip, json, math
from pathlib import Path
import numpy as np
from scipy.stats import poisson
R=Path('research/model_continuous'); O=R/'round_159'
shots={}
with gzip.open(R/'round_153/shot_crosscheck_rows.jsonl.gz','rt') as f:
 for line in f:
  s=json.loads(line); k=(s['gid'],s['period'],s['clock'],s['text'],s['athlete']); assert k not in shots and s['match_count']==1; shots[k]=s['score_value']
rows=[]
with gzip.open(R/'round_158/corrected_rows.csv.gz','rt') as f:
 rows=[r for r in csv.DictReader(f) if r['bucket']=='Q4_last6']
def seconds(c):
 a,b=c.split(':') if ':' in c else ('0',c); return int(a)*60+float(b)
def contrib(gid,e):
 out=collections.Counter(); ids=e.get('ath') or []; txt=e.get('x') or ''
 if ids:
  pid=str(ids[0])
  if ' makes ' in txt:
   v=shots[(gid,e['p'],e['c'],txt,pid)]; out[pid,'pts']+=v; out[pid,'tpm']+=int(v==3)
   if ' assists)' in txt and len(ids)>1: out[str(ids[1]),'ast']+=1
  if e.get('t') in ('Defensive Rebound','Offensive Rebound') and ' rebound' in txt.lower(): out[pid,'reb']+=1
 return out
bygame=collections.defaultdict(list)
for r in rows: bygame[r['gid']].append(r)
changed=[]; allres=[]; events_with_following=0
for gid,rr in sorted(bygame.items()):
 plays=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']
 i=next(i for i,e in enumerate(plays) if e['p']==4 and 0<seconds(e['c'])<=360); j=i+1
 while j<len(plays) and plays[j]['p']==4 and seconds(plays[j]['c'])==seconds(plays[i]['c']): j+=1
 events_with_following+=int(j>i+1)
 base=collections.Counter(); alt=collections.Counter()
 for e in plays[:i+1]: base.update(contrib(gid,e))
 alt.update(base)
 for e in plays[i+1:j]: alt.update(contrib(gid,e))
 for r in rr:
  mk=('pts','reb','ast') if r['market']=='pra' else (r['market'],); p=r['pid']
  old=sum(base[p,m] for m in mk); new=sum(alt[p,m] for m in mk); assert old==int(r['current']) and new>=old
  mean=float(r['pregame_mean']); rem=float(r['remaining']); k=int(r['threshold']); y=int(r['y'])
  def tail(mu,n): return 1. if n<=0 else float(poisson.sf(n-1,mu))
  def probs(c): return (1.,1.) if c>=k else (min(1.,tail(mean,k)/tail(mean,c)),tail(mean*rem/48,k-c))
  oi,oc=probs(old); ni,nc=probs(new); assert abs(oi-float(r['p_ignore']))<1e-9 and abs(oc-float(r['p_clock']))<1e-9
  def ll(p): p=max(.001,min(.999,p)); return -math.log(p if y else 1-p)
  ob=(oc-y)**2-(oi-y)**2; nb=(nc-y)**2-(ni-y)**2; ol=ll(oc)-ll(oi); nl=ll(nc)-ll(ni)
  x={'gid':gid,'pid':p,'market':r['market'],'old':old,'new':new,'threshold':k,'y':y,'old_ignore':oi,'old_clock':oc,'new_ignore':ni,'new_clock':nc,'old_brier_diff':ob,'new_brier_diff':nb,'old_ll_diff':ol,'new_ll_diff':nl}
  allres.append(x)
  if new!=old: changed.append(x)
clusters=collections.defaultdict(lambda:[0.,0.,0])
for x in allres:
 c=clusters[x['gid']]; c[0]+=x['new_brier_diff']-x['old_brier_diff']; c[1]+=x['new_ll_diff']-x['old_ll_diff']; c[2]+=1
v=np.array(list(clusters.values())); rng=np.random.default_rng(159); draws=[]
for _ in range(2000):
 b=v[rng.integers(0,len(v),size=len(v))].sum(axis=0); draws.append(b[:2]/b[2])
def avg(key):return sum(x[key] for x in allres)/len(allres)
metrics={'n':len(rows),'n_games':len(bygame),'n_ask':0,'games_with_following_same_clock_events':events_with_following,'changed_rows':len(changed),'changed_games':len({x['gid'] for x in changed}),'changed_by_market':dict(collections.Counter(x['market'] for x in changed)),'newly_reached_threshold':sum(x['old']<x['threshold']<=x['new'] for x in changed),'original_brier_clock_minus_ignore':avg('old_brier_diff'),'alternative_brier_clock_minus_ignore':avg('new_brier_diff'),'original_ll_clock_minus_ignore':avg('old_ll_diff'),'alternative_ll_clock_minus_ignore':avg('new_ll_diff'),'change_brier':avg('new_brier_diff')-avg('old_brier_diff'),'change_ll':avg('new_ll_diff')-avg('old_ll_diff'),'game_bootstrap_95_change_brier':np.quantile(np.array(draws)[:,0],[.025,.975]).tolist(),'game_bootstrap_95_change_ll':np.quantile(np.array(draws)[:,1],[.025,.975]).tolist(),'bootstrap_draws':2000,'seed':159}
(O/'tie_results.json').write_text(json.dumps(metrics,indent=2)+'\n')
with gzip.open(O/'tie_rows.csv.gz','wt',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(allres[0])); w.writeheader(); w.writerows(allres)
print(json.dumps(metrics,indent=2))
