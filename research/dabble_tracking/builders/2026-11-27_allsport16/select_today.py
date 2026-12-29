
import json,math
from collections import Counter
CORE={'nba':{'points','rebounds','assists','assists_points_rebounds','assists_rebounds','assists_points','points_rebounds','three-made'},
'nhl':{'shots','points','assists','goals'},
'nfl':{'receiving-yards','rushing-yards','receptions','passing-yards','rushing-yards_receiving-yards','passing-yards_rushing-yards','anytime-touchdown'},
'cfb':{'receiving-yards','rushing-yards','receptions','passing-yards','rushing-yards_receiving-yards','passing-yards_rushing-yards','anytime-touchdown'}}
TD={'anytime-touchdown'}
c=json.load(open('cands.json')); out=Counter(); pool=[]
print(Counter((x['league'],x['raw_type']) for x in c).most_common(60))
for x in c:
    if x['raw_type'] not in CORE.get(x['league'],()): out['not_core_mainline']+=1; continue
    if x['raw_type'] in TD|{'goals'} and x['side']=='under': out['less_not_offered_policy']+=1; continue
    if x['gap'] is not None and x['gap']>=0.08: out['gap8_model_far_above_market']+=1; continue
    if x['model_p'] is not None and x['model_p']<x['novig']-0.05: out['model_disagrees']+=1; continue
    x['model_src']='production model pmf (raw, uncalibrated)' if x['model_p'] is not None else 'none'
    pool.append(x)
pool.sort(key=lambda x:(round(x['novig'],3),(x['model_p'] or 0)), reverse=True)
pick=[];g=Counter();t=Counter();pl=set();pts=set()
for x in pool:
    if len(pick)==16: break
    if x['player'] in pl or g[x['espn_event']]>=4 or t[(x['league'],x['team'])]>=3: continue
    if x['league']=='nba' and x['family']=='pts':
        if x['team'] in pts: continue
        pts.add(x['team'])
    pick.append(x);pl.add(x['player']);g[x['espn_event']]+=1;t[(x['league'],x['team'])]+=1
alts=[x for x in pool if x not in pick and x['player'] not in pl][:6]
for x in sorted(pick,key=lambda x:(x['start_ts'],x['short'])): print(f"{x['novig']:.3f} m={x['model_p']} {x['start_pt']} {x['league']} {x['short']} {x['player']} {x['team']} {x['raw_type']} {x['line']} {x['side']} {x['dabble_decimal']}/{x['opp_decimal']} inj={x.get('injury')}")
print('joint',round(math.prod(x['novig'] for x in pick),6),len(pick),dict(out))
print('alts',[(x['player'],x['raw_type'],x['line'],x['side'],x['novig']) for x in alts])
print('pool by league',Counter(x['league'] for x in pool), 'top novig by league',{lg:max([x['novig'] for x in pool if x['league']==lg],default=None) for lg in CORE})
json.dump(dict(pick=pick,alts=alts,excluded=dict(out)),open('pick.json','w'),indent=1)
