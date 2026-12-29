#!/usr/bin/env python3
import collections, gzip, hashlib, json, math
from pathlib import Path
D=Path(__file__).resolve().parent
source=D.parent/'round_25/cohort.json.gz'; previous=D.parent/'round_178/cohort.json'
raw=json.load(gzip.open(source,'rt'))['legs']; cohort=json.loads(previous.read_text()); valid=[]
for x in raw:
    if x['date'] >= '2026-11-29' or x['series'] not in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBAPRA'): continue
    t=x['ticker'].split('-')
    if len(t)!=4 or t[0]!=x['series'] or not t[-1].isdigit() or int(t[-1])<=0: continue
    if x['side'] not in ('yes','no') or x['y'] not in (0,1): continue
    if any(not isinstance(x[z],(int,float)) or not math.isfinite(x[z]) or not 0<x[z]<1 for z in ('p','ask')): continue
    valid.append(x)
counts=collections.Counter((x['date'],x['ticker']) for x in valid)
valid=[x for x in valid if counts[(x['date'],x['ticker'])]==1]
groups=collections.defaultdict(list)
for x in valid: groups[(x['date'],x['game'],x['player'],x['series'])].append(x)
def yes(x): return x['p'] if x['side']=='yes' else 1-x['p']
def threshold(x):return int(x['ticker'].split('-')[-1])
others=[x['other'] for x in cohort['train'] if x['interval']]; assert others
selected=[]; rejects=collections.Counter()
for r in cohort['test']:
    mids=sorted([x for x in groups[tuple(r['key'])+(r['series'],)] if r['k']<threshold(x)<r['m']],key=threshold)
    if not mids: rejects['no_intermediate']+=1; continue
    nodes=[r['low'],*mids,r['high']]; probs=list(map(yes,nodes)); ks=list(map(threshold,nodes))
    if any(probs[i]<probs[i+1] for i in range(len(probs)-1)):rejects['nonmonotone']+=1;continue
    vals={}
    for i in range(len(nodes)-1):
        for k in range(ks[i],ks[i+1]): vals[k]=probs[i]+(probs[i+1]-probs[i])*(k-ks[i])/(ks[i+1]-ks[i])
    vals[ks[-1]]=probs[-1]
    masses=[vals[v]-vals[v+1] for v in range(r['k'],r['m'])]
    assert min(masses)>=-1e-12 and abs(sum(masses)-r['gap'])<1e-12
    x=dict(r);x['intermediates']=mids;x['rung']=min(r['ind'],sum(masses[v-r['k']]*sum(o<=r['m']-1-v for o in others)/len(others) for v in range(r['k'],r['m'])))
    selected.append(x)
rejects['included']=len(selected)
def metric(xs,field):
    if not xs:return None
    p=[r[field] for r in xs]; y=[r['y'] for r in xs]; n=len(xs); cp=[max(.001,min(.999,v)) for v in p]
    return {'n':n,'hits':sum(y),'mean':sum(p)/n,'brier':sum((a-b)**2 for a,b in zip(p,y))/n,'ll':sum(-b*math.log(a)-(1-b)*math.log1p(-a) for a,b in zip(cp,y))/n}
legs={}
for r in selected:
    for x in [r['low'],r['high'],r['pra'],*r['intermediates']]:
        key=(x['date'],x['ticker'],x['side'])
        if key in legs: assert legs[key]==x
        legs[key]=x
sides=list(legs.values())
result={'sha256':{str(p.relative_to(D.parent.parent.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (source,previous)},'counts':dict(rejects),'training_interval_count':len(others),'test':{'pairs':len(selected),'legs':len(sides),'intermediate_occurrences':sum(len(x['intermediates']) for x in selected),'distinct_intermediates':len({(z['date'],z['ticker'],z['side']) for x in selected for z in x['intermediates']}),'games':len({tuple(x['key'][:2]) for x in selected}),'player_games':len({tuple(x['key']) for x in selected}),'dates':sorted({x['key'][0] for x in selected}),'joint_hits':sum(x['y'] for x in selected),'series':dict(collections.Counter(x['series'] for x in selected))},'joint_scores':{k:metric(selected,k) for k in ('ind','allowance','rung')},'side_scores':{k:metric(sides,k) for k in ('p','ask')}}
(D/'cohort.json').write_text(json.dumps({'selected':selected,'sides':sides},separators=(',',':'))+'\n'); (D/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
