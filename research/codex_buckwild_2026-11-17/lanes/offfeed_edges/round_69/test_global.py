"""Chronological frozen test, player-shot baseline vs prior-season rink residual."""
import collections,csv,gzip,json,math
from pathlib import Path
import numpy as np
from scipy.stats import poisson
P=Path(__file__).resolve().parent
with gzip.open(P/'players.csv.gz','rt',newline='') as f: raw=list(csv.DictReader(f))
bydate=collections.defaultdict(list)
for r in raw:
 r.update({k:int(r[k]) for k in ('season','rink','home','player','shots')})
 if r['role'] in ('forwards','defense') and r['toi'] and sum(int(x) for x in r['toi'].split(':')) > 0:bydate[r['date']].append(r)
history=collections.defaultdict(lambda:collections.deque(maxlen=10))
resids=collections.defaultdict(lambda:[0.,0.]);pred=[]
for date,rs in sorted(bydate.items()):
 pending=[]
 for r in rs:
  hist=history[r['player']]
  if not r['home'] and len(hist)>=5:
   base=(sum(hist)+9)/(len(hist)+5)
   observed,expected=0.,0.
   for year in range(2021,r['season']):
    a,b=resids[(year,r['rink'])];observed+=a;expected+=b
   factor=max(.7,min(1.3,(observed+50)/(expected+50)))
   global_observed=sum(v[0] for (year,rink),v in resids.items() if year<r['season'])
   global_expected=sum(v[1] for (year,rink),v in resids.items() if year<r['season'])
   global_factor=max(.7,min(1.3,(global_observed+50)/(global_expected+50)))
   pending.append((r,base))
   if r['season'] in (2024,2025):pred.append((r,base*global_factor,base*factor))
 for r,base in pending:
  v=resids[(r['season'],r['rink'])];v[0]+=r['shots'];v[1]+=base
 for r in rs:history[r['player']].append(r['shots'])

def clustered(diff,groups,rng):
 order={}; sums=[];counts=[]
 for x,g in zip(diff,groups):
  if g not in order: order[g]=len(sums);sums.append(0.);counts.append(0)
  i=order[g];sums[i]+=float(x);counts[i]+=1
 sums=np.array(sums);counts=np.array(counts);n=len(sums)
 draws=rng.integers(n,size=(5000,n));means=sums[draws].sum(axis=1)/counts[draws].sum(axis=1)
 observed=float(np.mean(diff)); ci=np.quantile(means,[.025,.975]);p=min(1.,(1+np.count_nonzero(np.abs(means-observed)>=abs(observed)))/5001)
 return [float(ci[0]),float(ci[1])],float(p),n
rng=np.random.default_rng(690069);tests=[]
for year in (2024,2025):
 rows=[r for r in pred if r[0]['season']==year]
 for threshold in (2,3):
  y=np.array([r[0]['shots']>=threshold for r in rows],dtype=float)
  b=np.clip(poisson.sf(threshold-1,[r[1] for r in rows]),.005,.995);a=np.clip(poisson.sf(threshold-1,[r[2] for r in rows]),.005,.995)
  bl=-(y*np.log(b)+(1-y)*np.log1p(-b));al=-(y*np.log(a)+(1-y)*np.log1p(-a)); diff=bl-al
  if not len(rows):tests.append({'year':year,'threshold':threshold,'n':0,'p':1});continue
  gameci,p,ng=clustered(diff,[r[0]['game_id'] for r in rows],rng);dateci,_,nd=clustered(diff,[r[0]['date'] for r in rows],rng)
  tests.append({'year':year,'threshold':threshold,'n':len(rows),'games':ng,'dates':nd,'observed':float(y.mean()),'baseline_p':float(b.mean()),'adjusted_p':float(a.mean()),'baseline_ll':float(bl.mean()),'adjusted_ll':float(al.mean()),'gain':float(diff.mean()),'game_ci':gameci,'date_ci':dateci,'p':p,'baseline_brier':float(np.mean((y-b)**2)),'adjusted_brier':float(np.mean((y-a)**2)),'gate':len(rows)>=150 and ng>=20 and nd>=10})
# Local family: all four tests, including any uncomputable endpoints.
m=4;ind=sorted(range(m),key=lambda i:tests[i]['p']);harmonic=sum(1/i for i in range(1,m+1))
for label,factor in [('bh',1),('by',harmonic)]:
 q=1.
 for k in range(m,0,-1):
  i=ind[k-1];q=min(q,tests[i]['p']*m*factor/k);tests[i][label]=q
primary=[t for t in tests if t['threshold']==2]
valid=all(t.get('gate') for t in tests)
lead=valid and all(t['gain']>0 and t['game_ci'][0]>0 and t['by']<.1 and t['adjusted_brier']<=t['baseline_brier'] for t in primary)
out={'tests':tests,'tests_planned':4,'tests_computed':sum('gain' in x for x in tests),'verdict':'NEEDS_FORWARD_DATA' if not valid else ('DEVELOPMENTAL_LEAD' if lead else 'NOT_GO'),'source':json.loads((P/'source_audit.json').read_text()),'warnings':['Previously exposed seasons; conditional on playing; sampled games; rink label is home team; factors fixed in bootstrap; no price or promotion.']}
(P/'player_global_results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='source'},indent=2))
