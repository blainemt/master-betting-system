"""Dec 2 selection: blended p_est = mean(model, two-sided Dabble no-vig); NO per-game/per-team caps (Blaine Dec 3), 1/player; superseded by select_v2.py."""
import json,math
from collections import Counter
CORE={'nba':{'points','rebounds','assists','assists_points_rebounds','assists_rebounds','assists_points','points_rebounds','three-made'},
'nhl':{'shots','points','assists'},
'nfl':{'receiving-yards','rushing-yards','receptions','passing-yards','rushing-yards_receiving-yards','anytime-touchdown'}}
c=json.load(open('cands.json')); am={(o['player'],o['team']):o for o in json.load(open('nhl_assist_model.json'))}
out=Counter(); pool=[]
for x in c:
    if x['raw_type'] not in CORE.get(x['league'],()): out['not_core']+=1; continue
    if x['raw_type']=='anytime-touchdown' and x['side']=='under': out['atd_no']+=1; continue
    if x['league']=='nhl' and x['raw_type']=='assists' and x['side']=='under' and x['line']==0.5:
        o=am.get((x['player'],x['team']))
        if o: x['model_p']=o['assist_model_p']; x['gap']=round(o['assist_model_p']-x['novig'],4); x['model_src']=f"NHL box-score assist model (lambda={o['lam']}, n={o['n_games']} GP), walk-forward calibrated"
    else:
        x['model_src']='production model pmf (data/predictions/*_2026-12-03), raw' if x['model_p'] is not None else 'none'
    if x['model_p'] is None: out['no_model']+=1; continue
    if x['gap']>=0.08: out['model_8plus_above_market']+=1; continue
    if x['gap']<=-0.05: out['model_5plus_below_market']+=1; continue
    x['p_est']=round((x['model_p']+x['novig'])/2,4); pool.append(x)
pool.sort(key=lambda x:(-(x['model_p']>=0.80),-x['p_est']))  # Dec 2 pref: model>=80% first
excl=set(json.load(open('exclude.json'))) if __import__('os').path.exists('exclude.json') else set()
pick=[];g=Counter();t=Counter();pl=set()
for x in pool:
    if len(pick)==16: break
    if x['player'] in excl or x['player'] in pl: continue
    pick.append(x);pl.add(x['player']);g[x['espn_event']]+=1;t[(x['league'],x['team'])]+=1
alts=[]
for x in pool:
    if len(alts)==10: break
    if x in pick or x['player'] in pl or x['player'] in excl or x['player'] in {a['player'] for a in alts}: continue
    alts.append(x)
for x in sorted(pick,key=lambda x:(x['start_ts'],x['short'])): print(f"{x['p_est']:.3f} m={x['model_p']} nv={x['novig']} {x['start_pt']} {x['league']} {x['short']} {x['player']} {x['team']} {x['raw_type']} {x['line']} {x['side']} {x['dabble_decimal']}/{x['opp_decimal']} {x['injury']}")
print('joint',round(math.prod(x['p_est'] for x in pick),5),len(pick),dict(out),'games',len(g))
for a in alts: print('ALT',a['p_est'],a['player'],a['team'],a['short'],a['raw_type'],a['line'],a['side'],a['start_pt'])
json.dump(dict(pick=pick,alts=alts,excluded=dict(out)),open('pick.json','w'),indent=1)
