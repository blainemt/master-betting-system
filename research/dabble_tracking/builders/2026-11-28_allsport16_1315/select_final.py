import json,math,sys
from collections import Counter,defaultdict
sys.path.insert(0,'.')
import assist_model as am
rows=am.load(); by,pri=am.fit(rows)
pred=json.load(open('/workspace/master-betting/data/predictions/nhl_2026-11-28.json'))['players']
pid={am.norm(p['display']):(int(p['athlete_id']),k) for k,p in pred.items()}
# NHL API playerId == ESPN athlete id for these (model file uses NHL ids)
pool=json.load(open('pick.json'))['pick']+json.load(open('pick.json'))['alts']
cands=json.load(open('cands.json'))
pos={}
import collections
for r in rows: pos[r['pid']]=r['pos']
out=[]
for x in cands:
    if x['league']!='nhl' or x['raw_type']!='assists' or x['side']!='under' or x['line']!=0.5: continue
    k=pid.get(am.norm(x['player']))
    if not k: continue
    i=k[0]
    if i not in pos: continue
    p,lam,z,n=am.p0(by,pri,i,pos[i])
    if n<8: continue
    x['assist_model_p']=round(p,4); x['lam']=round(lam,3); x['n_games']=n; x['p_est']=round((p+x['novig'])/2,4); x['nhl_id']=i
    x['gap_assist']=round(p-x['novig'],4); out.append(x)
print(len(out))
out.sort(key=lambda x:-x['p_est'])
for x in out[:40]: print(x['p_est'],x['assist_model_p'],x['novig'],x['n_games'],x['lam'],x['player'],x['team'],x['short'],x['start_pt'],x['dabble_decimal'])
json.dump(out,open('nhl_assist_cands.json','w'))
