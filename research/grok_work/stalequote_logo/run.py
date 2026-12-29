"""Stale-quote slice, LOGO by date (pre-stated 2026-11-11 ~00:40 PT, before looking):
age = panel freeze cutoff (20:00 UTC on date; Nov 10 panel cutoff from meta if present) minus quote_at. Stale = age >= 2h.
In the stale slice fit logit model weight w on 3 dates, apply to 4th.
SUCCESS iff stale-slice held-out LL(q) < LL(mkt) on >=3/4 dates AND pooled game-cluster CI of LL(q)-LL(mkt) < 0. Paper only."""
import gzip,json,math,random
from datetime import datetime,timezone
exec(open('../overshift_logo/run.py').read().split("def fit(rows)")[0])
def age(r,d):
    c=datetime.fromisoformat(d+'T20:00:00+00:00');return (c-datetime.fromisoformat(r['quote_at'])).total_seconds()/3600
dist={}
for d in D:
    a=[age(r,d) for r in D[d]];a.sort();dist[d]=dict(n=len(a),p10=round(a[len(a)//10],2),med=round(a[len(a)//2],2),p90=round(a[9*len(a)//10],2),stale=sum(x>=2 for x in a))
    D[d]=[r for r in D[d] if age(r,d)>=2]
print(json.dumps(dist))
q=lambda r,w:S(w*L(r['p'])+(1-w)*L(r['m']))
fit=lambda X:min((sum(ll(q(r,i/50),r['y']) for r in X),i/50) for i in range(51))[1]
out={'age_dist':dist};allr=[]
for d in D:
    tr=[r for k in D if k!=d for r in D[k]]
    if not D[d] or not tr:out[d]='empty';continue
    w=fit(tr)
    for r in D[d]:r['q']=q(r,w)
    n=len(D[d]);out[d]=dict(n=n,games=len({r['g'] for r in D[d]}),w=w,LL_q=round(sum(ll(r['q'],r['y']) for r in D[d])/n,4),LL_mkt=round(sum(ll(r['m'],r['y']) for r in D[d])/n,4),LL_model=round(sum(ll(r['p'],r['y']) for r in D[d])/n,4));allr+=D[d]
if allr:
    G={};[G.setdefault(r['g'],[]).append(ll(r['q'],r['y'])-ll(r['m'],r['y'])) for r in allr];gs=list(G);random.seed(7);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];v=[x for g in s for x in G[g]];bs.append(sum(v)/len(v))
    bs.sort();wins=sum(isinstance(out[d],dict) and out[d]['LL_q']<out[d]['LL_mkt'] for d in D)
    out['pooled']=dict(n=len(allr),games=len(gs),dLL=round(sum(x for g in gs for x in G[g])/len(allr),4),ci=[round(bs[50],4),round(bs[1949],4)],wins=wins,full_w=fit(allr))
    out['success']=wins>=3 and bs[1949]<0
json.dump(out,open('result.json','w'),indent=1);print(json.dumps(out,indent=1))
