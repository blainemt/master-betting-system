import json
from collections import Counter,defaultdict
from build_conf import CONF
c=json.load(open('cands.json'))
c=[x for x in c if not (x['gap'] is not None and x['gap']>=0.08)]
c.sort(key=lambda x:(-x['novig'],x['start_ts']))
pick=[];g=Counter();t=Counter();pl=set();fams=defaultdict(set)
for x in c:
    if len(pick)==16: break
    if x['player'] in pl or g[x['espn_event']]>=2 or t[x['team']]>=2: continue
    if any(f in CONF[x['family']] for f in fams[x['team']]): continue
    pick.append(x);pl.add(x['player']);g[x['espn_event']]+=1;t[x['team']]+=1;fams[x['team']].add(x['family'])
nxt=[x for x in c if x not in pick][:0]
for x in sorted(pick,key=lambda x:(x['start_ts'],x['short'])): print(f"{x['novig']:.3f}",x['start_pt'],x['short'],x['player'],x['team'],x['raw_type'],x['line'],x['side'],x['dabble_decimal'],x['updated'])
import math
print('joint',math.prod(x['novig'] for x in pick), len(pick))
json.dump(pick,open('pick.json','w'))
