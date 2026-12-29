"""Panel check of the overnight proposal 'drop legs with model−market gap ≥0.10' (pre-stated ~01:22 PT, before running).
Population: every frozen panel line Nov 5/6/7/10, side = the side the model favors with model prob ≥0.70 (leg-like). gap = model side prob − market side prob.
CONFIRM iff in gap≥0.10 rows, market LL < model LL on ≥3/4 dates AND pooled hit rate is closer to market mean than model mean, with
pooled game-cluster CI of (hit − model mean) < 0. Also report gap<0.10 rows as contrast. Paper only."""
import json,random
exec(open('../overshift_logo/run.py').read().split("def fit(rows)")[0])
def legs(rows):
    out=[]
    for r in rows:
        for ps,ms,ys in ((r['p'],r['m'],r['y']),(1-r['p'],1-r['m'],1-r['y'])):
            if ps>=0.70:out.append(dict(g=r['g'],p=ps,m=ms,y=ys,gap=ps-ms))
    return out
res={};pool={'big':[],'small':[]}
for d in D:
    L_=legs(D[d]);res[d]={}
    for k,X in (('big',[x for x in L_ if x['gap']>=0.10]),('small',[x for x in L_ if x['gap']<0.10])):
        pool[k]+=X;n=len(X)
        res[d][k]=dict(n=n,hit=round(sum(x['y'] for x in X)/n,3),model=round(sum(x['p'] for x in X)/n,3),mkt=round(sum(x['m'] for x in X)/n,3),
           LL_model=round(sum(ll(x['p'],x['y']) for x in X)/n,4),LL_mkt=round(sum(ll(x['m'],x['y']) for x in X)/n,4)) if n else dict(n=0)
def summ(X):
    n=len(X);G={};[G.setdefault(x['g'],[]).append(x['y']-x['p']) for x in X];gs=list(G);random.seed(7);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];v=[y for g in s for y in G[g]];bs.append(sum(v)/len(v))
    bs.sort();h=sum(x['y'] for x in X)/n;pm=sum(x['p'] for x in X)/n;mm=sum(x['m'] for x in X)/n
    return dict(n=n,games=len(gs),hit=round(h,3),model=round(pm,3),mkt=round(mm,3),hit_minus_model=round(h-pm,3),ci=[round(bs[50],3),round(bs[1949],3)],
      LL_model=round(sum(ll(x['p'],x['y']) for x in X)/n,4),LL_mkt=round(sum(ll(x['m'],x['y']) for x in X)/n,4))
res['pooled']={k:summ(v) for k,v in pool.items()}
B=res['pooled']['big'];wins=sum(res[d]['big'].get('n',0)>0 and res[d]['big']['LL_mkt']<res[d]['big']['LL_model'] for d in D)
res['confirm']=bool(wins>=3 and abs(B['hit']-B['mkt'])<abs(B['hit']-B['model']) and B['ci'][1]<0);res['date_wins']=wins
json.dump(res,open('result.json','w'),indent=1);print(json.dumps(res,indent=1))
