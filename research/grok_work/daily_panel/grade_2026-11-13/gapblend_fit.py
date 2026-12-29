"""Fit (Nov 11-13 frozen panels) a gap-bucketed logit blend: L = Lm + w_b*(Lp-Lm), w_b by |p-m| bucket (<0.05, 0.05-0.10, >=0.10). Grid 0..1 step .05. Freeze for Nov 14-16 test."""
import sys,json,math
DP='/workspace/master-betting/research/grok_work/daily_panel'
src=open(f'{DP}/grade_day.py').read().split("out={'date'")[0]
rows=[]
for d in ('2026-11-11','2026-11-12','2026-11-13'):
    sys.argv=['x',d,f'{DP}/panel_{d}_frozen.jsonl.gz'];ns={};exec(src,ns);rows+=ns['rows']
L,S,ll=ns['L'],ns['S'],ns['ll']
bk=lambda r:0 if abs(r['p']-r['m'])<0.05 else (1 if abs(r['p']-r['m'])<0.10 else 2)
out={}
for b in (0,1,2):
    X=[r for r in rows if bk(r)==b];best=None
    for i in range(21):
        w=i/20;v=sum(ll(S(L(r['m'])+w*(L(r['p'])-L(r['m']))),r['y']) for r in X)/len(X)
        if best is None or v<best[1]:best=(w,v)
    out[b]=dict(n=len(X),w=best[0],LL=round(best[1],4),LL_mkt=round(sum(ll(r['m'],r['y']) for r in X)/len(X),4))
json.dump(out,open(f'{DP}/grade_2026-11-13/gapblend_fit_1111_1113.json','w'),indent=1);print(json.dumps(out))
