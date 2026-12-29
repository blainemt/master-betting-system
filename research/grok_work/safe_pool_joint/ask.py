"""Retro at the ASK (pre-stated ~02:05 PT): agreement legs (model side ≥0.70, gap vs no-vig mid <0.10) and all ≥0.70-mid legs; compare hit vs mean ask
of that side. Edge exists only if hit − ask > 0 with game-cluster CI > 0. Also market-only favorites (mid ≥0.80) as a pure fav-longshot check."""
import json,random
exec(open('../overshift_logo/run.py').read().split("def fit(rows)")[0])
def summ(X):
    n=len(X);G={};[G.setdefault(g,[]).append(y-a) for g,y,a in X];gs=list(G);random.seed(7);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];v=[z for g in s for z in G[g]];bs.append(sum(v)/len(v))
    bs.sort();return dict(n=n,games=len(gs),hit=round(sum(y for _,y,_ in X)/n,3),ask=round(sum(a for *_,a in X)/n,3),edge=round(sum(y-a for _,y,a in X)/n,4),ci=[round(bs[50],4),round(bs[1949],4)])
S={'agree_model70':[],'mid80_any':[],'mid90_any':[]};per={}
for d in D:
    for r in D[d]:
        for ps,ms,ys,a in ((r['p'],r['m'],r['y'],r['over_ask']),(1-r['p'],1-r['m'],1-r['y'],r['under_ask'])):
            if ps>=0.70 and ps-ms<0.10:S['agree_model70'].append((r['g'],ys,a));per.setdefault(d,[]).append((r['g'],ys,a))
            if ms>=0.80:S['mid80_any'].append((r['g'],ys,a))
            if ms>=0.90:S['mid90_any'].append((r['g'],ys,a))
out={k:summ(v) for k,v in S.items()};out['agree_by_date']={d:summ(v) for d,v in per.items()}
json.dump(out,open('ask_result.json','w'),indent=1);print(json.dumps(out,indent=1))
