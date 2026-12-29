#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
D=Path(__file__).resolve().parent
prior=D.parent/'round_179/cohort.json'; training=D.parent/'round_178/cohort.json'
prev=json.loads(prior.read_text()); train=[r for r in json.loads(training.read_text())['train'] if r['interval']]
assert train and all(r['key'][0]<'2026-11-27' for r in train)
def yes(x): return x['p'] if x['side']=='yes' else 1-x['p']
def threshold(x): return int(x['ticker'].rsplit('-',1)[1])
rows=[]
for r in prev['selected']:
    nodes=[r['low'],*r['intermediates'],r['high']]; ks=list(map(threshold,nodes)); ps=list(map(yes,nodes)); parts=[]
    assert ks==sorted(ks) and all(ps[i]>=ps[i+1] for i in range(len(ps)-1))
    for v in range(r['k'],r['m']):
        i=next(i for i in range(len(ks)-1) if ks[i]<=v<ks[i+1])
        mass=(ps[i]-ps[i+1])/(ks[i+1]-ks[i]); lim=r['m']-1-v
        pool=sum(z['other']<=lim for z in train)/len(train)
        same=[z for z in train if z['component']==v]
        cond=(sum(z['other']<=lim for z in same)+10*pool)/(len(same)+10)
        parts.append({'v':v,'mass':mass,'allowance':lim,'pool_cdf':pool,'same_n':len(same),'conditional_cdf':cond})
    pooled=min(r['ind'],sum(x['mass']*x['pool_cdf'] for x in parts))
    assert abs(pooled-r['rung'])<1e-12
    rows.append({'key':r['key'],'series':r['series'],'k':r['k'],'m':r['m'],'y':r['y'],'ind':r['ind'],'pooled':pooled,'conditional':min(r['ind'],sum(x['mass']*x['conditional_cdf'] for x in parts)),'parts':parts})
def scores(rows,field):
    n=len(rows); ps=[r[field] for r in rows]; ys=[r['y'] for r in rows]; q=[max(.001,min(.999,p)) for p in ps]
    return {'n':n,'hits':sum(ys),'mean':sum(ps)/n,'brier':sum((p-y)**2 for p,y in zip(ps,ys))/n,'ll':sum(-y*math.log(p)-(1-y)*math.log1p(-p) for p,y in zip(q,ys))/n}
sides=prev['sides']; counts=collections.Counter(x['component'] for x in train)
result={'hashes':{str(p.relative_to(D.parents[2])):hashlib.sha256(p.read_bytes()).hexdigest() for p in (prior,training)},'training':{'interval_triads':len(train),'games':len({tuple(x['key'][:2]) for x in train}),'dates':sorted({x['key'][0] for x in train}),'component_counts':dict(sorted(counts.items()))},'test':{'pairs':len(rows),'games':len({tuple(x['key'][:2]) for x in rows}),'player_games':len({tuple(x['key']) for x in rows}),'dates':sorted({x['key'][0] for x in rows}),'joint_hits':sum(x['y'] for x in rows),'sides':len(sides),'series':dict(collections.Counter(x['series'] for x in rows)),'parts':sum(len(x['parts']) for x in rows),'parts_with_no_same_training':sum(x['same_n']==0 for r in rows for x in r['parts'])},'joint_scores':{k:scores(rows,k) for k in ('ind','pooled','conditional')},'side_scores':{k:scores(sides,k) for k in ('p','ask')}}
(D/'cohort.json').write_text(json.dumps({'rows':rows,'sides':sides},separators=(',',':'))+'\n'); (D/'results.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
