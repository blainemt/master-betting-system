"""Pre-registered (23:40 PT log): pooled form C (c=0.10 frozen) over prospective Nov 10 + Nov 11 frozen panels.
SUCCESS iff LL(formC)-LL(market) game-cluster CI < 0. Paper only, no fitting."""
import sys,json
src=open('grade_day.py').read().split("out={'date'")[0]
allr=[]
for d,f in (('2026-11-10','../minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz'),('2026-11-11','panel_2026-11-11_frozen.jsonl.gz')):
    sys.argv=['x',d,f];ns={};exec(src,ns)
    for r in ns['rows']:r['g']=f"{d}:{r['g']}";r['d']=d
    allr+=ns['rows']
ns['rows']=allr;rows=allr;ll=ns['ll'];cl=ns['cl'];boot=ns['boot']
C=lambda r:cl(r['p']+min(1,abs(r['p']-r['m'])/0.10)*(r['m']-r['p']))
H=lambda r:(r['p']+r['m'])/2
mean=lambda X,f:round(sum(f(r) for r in X)/len(X),4)
out=dict(n=len(rows),games=len({r['g'] for r in rows}),
 LL=dict(model=mean(rows,lambda r:ll(r['p'],r['y'])),market=mean(rows,lambda r:ll(r['m'],r['y'])),formC=mean(rows,lambda r:ll(C(r),r['y'])),b5050=mean(rows,lambda r:ll(H(r),r['y']))),
 formC_minus_market=boot(rows,lambda r:ll(C(r),r['y'])-ll(r['m'],r['y'])),
 formC_minus_5050=boot(rows,lambda r:ll(C(r),r['y'])-ll(H(r),r['y'])),
 per_date={d:mean([r for r in rows if r['d']==d],lambda r:ll(C(r),r['y'])-ll(r['m'],r['y'])) for d in ('2026-11-10','2026-11-11')})
out['success']=out['formC_minus_market'][1][1]<0
json.dump(out,open('formC_pooled_1110_1111.json','w'),indent=1);print(json.dumps(out,indent=1))
