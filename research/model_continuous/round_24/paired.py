#!/usr/bin/env python3
"""Recompute paired old/new score differences on common graded selections."""
import json,gzip,math,random
from pathlib import Path
from collections import defaultdict,Counter
O=Path(__file__).resolve().parent; R=O.parents[2];BASE=R/'data/paper_trial_2026-11-06_to_2026-12-05/days'
s=json.loads((O/'selections.json').read_text());pop={'off':{},'on':{}}
for date,variants in s['days'].items():
 gp=sorted((BASE/date).glob('leg_grades_*.json.gz'))[-1]
 with gzip.open(gp,'rt') as f:g=json.load(f)
 gr=defaultdict(set)
 for x in g:gr[(x['ticker'],x['side'])].add(x['grade'])
 for mode,plans in variants.items():
  for t in plans.values():
   if t['status']!='paper_ticket':continue
   for c in t['legs']:
    grades=gr[(c['ticker'],c['side'])]
    if len(grades)!=1 or next(iter(grades)) not in ('win','loss'):continue
    k=(date,c['ticker'],c['side']);assert k not in pop[mode]
    pop[mode][k]={'date':date,'sport':c['league'],'game':str(c['event_id']),'market':c['market'],'side':c['side'],'p':c['model_p'],'raw':c['raw_p'],'ask':c['ask'],'y':int(next(iter(grades))=='win')}
common=pop['off'].keys()&pop['on'].keys();union=pop['off'].keys()|pop['on'].keys();result={'union_by_sport':{},'common_by_sport':{},'paired_prop_scores':{}}
for sport in ('nba','nhl','nfl'):
 u=[pop['off'].get(k) or pop['on'][k] for k in union];u=[r for r in u if r['sport']==sport]
 result['union_by_sport'][sport]={'legs':len(u),'games':len({(r['date'],r['game']) for r in u}),'dates':len({r['date'] for r in u})}
 kk=[k for k in common if pop['off'][k]['sport']==sport and pop['off'][k]['market'].startswith('PROP:')]
 result['common_by_sport'][sport]=len(kk)
 if not kk:continue
 days=defaultdict(lambda:[0,0.,0.])
 for k in sorted(kk):
  a,b=pop['off'][k],pop['on'][k];assert (a['ask'],a['y'],a['raw'])==(b['ask'],b['y'],b['raw'])
  y=a['y'];x=a['p'];z=b['p'];v=days[a['date']];v[0]+=1;v[1]+=(z-y)**2-(x-y)**2
  def loss(p):
   p=max(.001,min(.999,p));return -(y*math.log(p)+(1-y)*math.log1p(-p))
  v[2]+=loss(z)-loss(x)
 d=sorted(days);n=sum(v[0] for v in days.values());rng=random.Random(24);bs=[[],[]]
 for _ in range(10000):
  sample=[days[rng.choice(d)] for x in d];nn=sum(v[0] for v in sample)
  for i in range(2):bs[i].append(sum(v[i+1] for v in sample)/nn)
 result['paired_prop_scores'][sport]={'n':n,'dates':len(d),'brier_delta':sum(v[1] for v in days.values())/n,'ll_delta':sum(v[2] for v in days.values())/n,'brier_ci':[sorted(bs[0])[249],sorted(bs[0])[9749]],'ll_ci':[sorted(bs[1])[249],sorted(bs[1])[9749]]}
(O/'paired.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(json.dumps(result,indent=2))
