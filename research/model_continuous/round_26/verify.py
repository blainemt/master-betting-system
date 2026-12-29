#!/usr/bin/env python3
import gzip, hashlib, json, math, random
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
result=json.loads((HERE/'results.json').read_text())
cohort=json.loads(gzip.decompress((HERE/'cohort.json.gz').read_bytes()))
for name,h in result['inputs_sha256'].items(): assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h, name
reconstructed=[]
for name in sorted(result['inputs_sha256']):
    if not name.endswith('.json.gz'): continue
    path=ROOT/name; date=path.parent.name
    snapshots=sorted(path.parent.glob('leg_grades_*.json.gz')); assert snapshots[-1]==path
    source=json.loads(gzip.decompress(path.read_bytes())); candidates=defaultdict(list)
    for i,r in enumerate(source):
        p,a=r.get('model_p'),r.get('ask'); t=r.get('ticker')
        numeric=lambda x:isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
        if r.get('grade') in ('win','loss') and numeric(p) and 0<=p<=1 and numeric(a) and 0<a<1 and isinstance(t,str) and t: candidates[t].append((i,r))
    for ticker,rs in candidates.items():
        i,r=max(rs,key=lambda x:x[1]['model_p']); sport=r['league']; p=r['model_p']; market=str(r.get('market'))
        if not market.startswith('PROP') or not (sport=='nba' and p>=.95 or sport=='nfl' and .8<=p<=.9): continue
        assert r.get('side') in ('yes','no')
        reconstructed.append((name,i,date,ticker,r['side'],sport,p,r['ask'],int(r['grade']=='win'),r.get('p_method')))
found=[(r['source'],r['source_index'],r['date'],r['ticker'],r['side'],r['sport'],r['p'],r['ask'],r['y'],r['p_method']) for r in cohort]
assert sorted(found)==sorted(reconstructed)
assert len(found)==len(set((r[2],r[3]) for r in found))
assert all(r['method']=='unknown' and r['p_method'] is None and r['rule']==r['ask'] for r in cohort)
for sport in ('nba','nfl'):
    rows=[r for r in cohort if r['sport']==sport]; out=result['scores'][sport]['all']; n=len(rows)
    assert out==result['scores'][sport]['unknown']
    assert n==out['n'] and sum(r['y'] for r in rows)==out['hits']
    assert len({r['ticker'].split('-')[1] for r in rows})==out['games']
    dates=sorted({r['date'] for r in rows}); assert dates==out['dates']
    for key,field in [('mean_p','p'),('mean_ask','ask'),('mean_rule','rule')]: assert abs(out[key]-sum(r[field] for r in rows)/n)<1e-12
    def diff(r,metric):
        def loss(p):
            if metric=='brier': return (p-r['y'])**2
            p=max(.001,min(.999,p)); return -math.log(p if r['y'] else 1-p)
        return loss(r['p'])-loss(r['ask'])
    bydate={d:[r for r in rows if r['date']==d] for d in dates}
    rng=random.Random(26); draws={'brier':[],'ll':[]}
    for _ in range(10000):
        sample=[bydate[rng.choice(dates)] for d in dates]; den=sum(map(len,sample))
        for met in draws: draws[met].append(sum(diff(r,met) for block in sample for r in block)/den)
    for met in draws:
        v=sorted(draws[met]); actual=out['comparisons']['p_minus_ask_'+met]
        assert abs(actual['mean']-sum(diff(r,met) for r in rows)/n)<1e-12
        assert all(abs(a-b)<1e-12 for a,b in zip(actual['ci95'],[v[249],v[9749]]))
        assert out['comparisons']['rule_minus_ask_'+met]=={'mean':0.0,'ci95':[0.0,0.0]}
    print(sport,'legs',n,'hits',out['hits'],'games',out['games'],'dates',len(dates))
print('total',len(cohort),'sport-games',len({(r['sport'],r['ticker'].split('-')[1]) for r in cohort}),'dates',len({r['date'] for r in cohort}))
print('source hashes, full selection, side, scores and date bootstrap verified')
