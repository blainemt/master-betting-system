"""Descriptive mechanism breakdown of big-gap legs (model side ≥0.70, gap ≥0.10), pooled Nov 5/6/7/10. Stated before running: descriptive only,
no thresholds tuned. Splits: side (over/under), market, minutes-gap flag (|recent3−proj|≥3 where available), late-injury status listed."""
import json,collections
exec(open('../overshift_logo/run.py').read().split("def fit(rows)")[0])
L_=[]
for d in D:
    for r in D[d]:
        for side,ps,ms,ys in (('over',r['p'],r['m'],r['y']),('under',1-r['p'],1-r['m'],1-r['y'])):
            if ps>=0.70:L_.append(dict(d=d,side=side,mk=r['market'].replace('PROP:player_',''),p=ps,m=ms,y=ys,big=ps-ms>=0.10,
              mg=('na' if r.get('gap') is None else ('gap≥3' if abs(r['gap'])>=3 else 'gap<3')),inj=('listed' if (r.get('injury') or 'Not listed')!='Not listed' else 'none')))
def S(X):
    n=len(X);return None if not n else dict(n=n,hit=round(sum(x['y'] for x in X)/n,3),model=round(sum(x['p'] for x in X)/n,3),mkt=round(sum(x['m'] for x in X)/n,3))
out={}
for key in ('side','mk','mg','inj'):
    out[key]={}
    for v in sorted({x[key] for x in L_}):
        out[key][v]=dict(big=S([x for x in L_ if x[key]==v and x['big']]),small=S([x for x in L_ if x[key]==v and not x['big']]))
json.dump(out,open('mech_result.json','w'),indent=1);print(json.dumps(out,indent=1))
