#!/usr/bin/env python3
"""Fixed, exposed paired replay; no orders and no database access."""
import gzip, hashlib, json, math, random, sys
from pathlib import Path
from collections import defaultdict
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import alt_ladder as al
OUT = Path(__file__).resolve().parent
PARAM = ROOT / 'data/engine/alt_ladder_v1.json'
params = json.loads(PARAM.read_bytes())
assert params['leg_prob']['nba|prop']['w'] == .13
assert params['leg_prob']['nhl|prop']['w'] == .35
assert all(params['leg_prob'][x]['model_cap'] == .95 for x in ('nba|prop','nhl|prop'))
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def game(t):
    parts=t.split('-'); return parts[1] if len(parts)>1 else None
def values(p,a,y,sport,market):
    q=al.cal_prob(p,a,sport,market,params)
    def loss(v):
        v=min(.999,max(.001,v)); return -(y*math.log(v)+(1-y)*math.log1p(-v))
    return [(p-y)**2,(q-y)**2,(a-y)**2,loss(p),loss(q),loss(a)]
def summarize(rows):
    days=defaultdict(lambda:[0]*7)
    for r in rows:
        z=values(r['p'],r['a'],r['y'],r['sport'],r['market']); d=days[r['date']]; d[0]+=1
        for i,v in enumerate(z): d[i+1]+=v
    nights=sorted(days); arr=[days[d] for d in nights]; total=[sum(x[i] for x in arr) for i in range(7)]; n=total[0]
    rng=random.Random(19); boot=defaultdict(list)
    if len(nights)>1:
        for _ in range(10000):
            chosen=[arr[rng.randrange(len(arr))] for _ in arr]; s=[sum(x[i] for x in chosen) for i in range(7)]
            for name,i,j in [('old_ask_brier',1,3),('new_ask_brier',2,3),('new_old_brier',2,1),('old_ask_ll',4,6),('new_ask_ll',5,6),('new_old_ll',5,4)]: boot[name].append((s[i]-s[j])/s[0])
    diffs={}
    for name,i,j in [('old_ask_brier',1,3),('new_ask_brier',2,3),('new_old_brier',2,1),('old_ask_ll',4,6),('new_ask_ll',5,6),('new_old_ll',5,4)]:
        vals=sorted(boot[name]); diffs[name]={'mean':(total[i]-total[j])/n,'ci95':[vals[249], vals[9749]] if vals else None}
    return {'n':n,'n_dates':len(nights),'dates':nights,'ticker_game_keys':len({game(r['ticker']) for r in rows if game(r['ticker'])}),'score_differences':diffs,
      'old_eligible':sum(r['p']>r['a'] and r['p']<.99 and r['p']-r['a']<.08 and r['p']>=.75 and r['a']>=.75 for r in rows),
      'new_eligible':sum((lambda q:q>r['a'] and q<.99 and q-r['a']<.08 and q>=.75 and r['a']>=.75)(al.cal_prob(r['p'],r['a'],r['sport'],r['market'],params)) for r in rows)}
rows=[]; inputs={str(PARAM.relative_to(ROOT)):digest(PARAM)}
for day in sorted((ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days').glob('2026-*')):
    if day.name > '2026-11-27': continue
    files=sorted(day.glob('leg_grades_*.json.gz'))
    if not files: continue
    path=files[-1]; inputs[str(path.relative_to(ROOT))]=digest(path); best={}
    with gzip.open(path,'rt') as f: data=json.load(f)
    for l in data:
        if l.get('grade') not in ('win','loss'): continue
        p,a=l.get('model_p'),l.get('ask')
        if not isinstance(p,(int,float)) or not isinstance(a,(int,float)) or not (0<=p<=1 and 0<a<1): continue
        ticker=l['ticker']
        if ticker not in best or p>best[ticker]['p']:
            best[ticker]={'ticker':ticker,'date':day.name,'sport':l['league'],'market':str(l.get('market')),'p':float(p),'a':float(a),'y':int(l['grade']=='win')}
    rows.extend(best.values())
out={'inputs_sha256':inputs,'paper':{}}
for sport in ('nba','nhl'):
    sub=[r for r in rows if r['sport']==sport and r['market'].startswith('PROP')]
    if sub: out['paper'][sport]=summarize(sub)
p=ROOT/'research/model_continuous/round_18/results_refreshed.json'; out['inputs_sha256'][str(p.relative_to(ROOT))]=digest(p)
a=json.loads(p.read_text())['rows']; r=[{'p':x['p'],'a':x['ask'],'y':x['hit'],'sport':'nhl','market':'PROP:player_points','date':x['date'],'ticker':x['ticker']} for x in a]
out['nhl_points_no_exposed']=summarize(r)
(OUT/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='inputs_sha256'},indent=2))
