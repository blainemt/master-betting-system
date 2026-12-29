
import json,math
from collections import Counter
core={'receiving-yards','rushing-yards','receptions','passing-yards','rushing-yards_receiving-yards','passing-yards_rushing-yards'}
c=json.load(open('cands.json')); out=Counter(); pool=[]
for x in c:
    if x['raw_type'] not in core: out['not_core_mainline']+=1; continue
    if x['gap'] is not None and x['gap']>=0.08: out['gap8_model_far_above_market']+=1; continue
    if x['model_p'] is not None and x['model_p']<x['novig']-0.05: out['model_disagrees']+=1; continue
    x['model_src']='production NFL model pmf (raw, uncalibrated)' if x['model_p'] is not None else 'none'
    pool.append(x)
def score(x): return (round(x['novig'],3), (x['model_p'] or 0))
pool.sort(key=score, reverse=True)
pick=[];g=Counter();t=Counter();pl=set()
for x in pool:
    if len(pick)==16: break
    if x['player'] in pl or g[x['espn_event']]>=6 or t[(x['league'],x['team'])]>=4: continue
    pick.append(x);pl.add(x['player']);g[x['espn_event']]+=1;t[(x['league'],x['team'])]+=1
alts=[x for x in pool if x not in pick and x['player'] not in pl][:6]
for x in sorted(pick,key=lambda x:(x['start_ts'],x['short'])): print(f"{x['novig']:.3f} m={x['model_p']} {x['start_pt']} {x['short']} {x['player']} {x['team']} {x['pos']} {x['raw_type']} {x['line']} {x['side']} {x['dabble_decimal']}/{x['opp_decimal']} upd={x['updated'][:16]}")
print('joint',round(math.prod(x['novig'] for x in pick),6),len(pick),dict(out))
print('alts',[(x['player'],x['raw_type'],x['line'],x['side'],x['novig']) for x in alts])
json.dump(dict(pick=pick,alts=alts,excluded=dict(out)),open('pick.json','w'),indent=1)

