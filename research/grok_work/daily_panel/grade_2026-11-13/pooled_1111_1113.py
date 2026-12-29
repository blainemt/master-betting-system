"""Pooled Nov 11-13 frozen panels: T1 (50/50 - market LL, promote iff CI upper<0) and B (big-gap hit-model). Game-cluster bootstrap 2000 seed 32. No refits."""
import sys,json
DP='/workspace/master-betting/research/grok_work/daily_panel'
src=open(f'{DP}/grade_day.py').read().split("out={'date'")[0]
rows=[]
for d in ('2026-11-11','2026-11-12','2026-11-13'):
    sys.argv=['x',d,f'{DP}/panel_{d}_frozen.jsonl.gz'];ns={};exec(src,ns);rows+=ns['rows']
boot=ns['boot'];ll=ns['ll']
out={'n':len(rows),'games':len({r['g'] for r in rows})}
out['LL']={k:round(sum(ll(f(r),r['y']) for r in rows)/len(rows),4) for k,f in (('model',lambda r:r['p']),('market',lambda r:r['m']),('5050',lambda r:(r['p']+r['m'])/2))}
out['5050_minus_market']=boot(rows,lambda r:ll((r['p']+r['m'])/2,r['y'])-ll(r['m'],r['y']))
for w in (0.25,):
    out[f'w{w}_minus_market']=boot(rows,lambda r:ll(w*r['p']+(1-w)*r['m'],r['y'])-ll(r['m'],r['y']))
big=[];agree=[]
for r in rows:
    for ps,ms,ys,a in ((r['p'],r['m'],r['y'],r['over_ask']),(1-r['p'],1-r['m'],1-r['y'],r['under_ask'])):
        if ps>=0.70:(big if ps-ms>=0.10 else agree).append(dict(g=r['g'],p=ps,m=ms,y=ys,a=a))
s=lambda X:dict(n=len(X),hit=round(sum(x['y'] for x in X)/len(X),3),model=round(sum(x['p'] for x in X)/len(X),3),mkt=round(sum(x['m'] for x in X)/len(X),3))
out['big']=s(big);out['big_hit_minus_model']=boot(big,lambda x:x['y']-x['p']);out['big_hit_minus_mkt']=boot(big,lambda x:x['y']-x['m'])
A=[x for x in agree if x['a'] is not None];out['agree']=s(agree);out['agree_hit_minus_ask']=boot(A,lambda x:x['y']-x['a'])
json.dump(out,open(f'{DP}/grade_2026-11-13/pooled_1111_1113.json','w'),indent=1);print(json.dumps(out))
