"""Joint-hit calibration of 'safe pool' stacks (pre-stated ~01:55 PT): pool = panel legs with model side ≥0.70 and gap <0.10, Nov 5/6/7/10.
Random 8-leg tickets per date, ≤1 leg per player, ≤2 legs per game (mirrors builder), 4,000 tickets/date, seed 11.
Compare realized all-hit rate vs predicted (mean product of model p; of market p). Uncertainty: game-cluster bootstrap of the whole procedure is heavy,
so report date-level spread. Descriptive calibration check for ticket building, no tuning."""
import json,random
exec(open('../overshift_logo/run.py').read().split("def fit(rows)")[0])
random.seed(11);out={}
for d in D:
    pool=[]
    for r in D[d]:
        for ps,ms,ys in ((r['p'],r['m'],r['y']),(1-r['p'],1-r['m'],1-r['y'])):
            if ps>=0.70 and ps-ms<0.10:pool.append((r['g'],r['player'],ps,ms,ys))
    res=[]
    for _ in range(4000):
        random.shuffle(pool);t=[];pl=set();gc={}
        for x in pool:
            if x[1] in pl or gc.get(x[0],0)>=2:continue
            t.append(x);pl.add(x[1]);gc[x[0]]=gc.get(x[0],0)+1
            if len(t)==8:break
        if len(t)<8:continue
        pm=pmk=1;y=1
        for x in t:pm*=x[2];pmk*=x[3];y*=x[4]
        res.append((pm,pmk,y))
    n=len(res)
    if not n:out[d]=dict(pool=len(pool),tickets=0,note="too few games for 8 legs at <=2/game");continue
    out[d]=dict(pool=len(pool),tickets=n,pred_model=round(sum(a for a,_,_ in res)/n,3),pred_mkt=round(sum(b for _,b,_ in res)/n,3),realized=round(sum(c for *_,c in res)/n,3))
json.dump(out,open('result.json','w'),indent=1);print(json.dumps(out,indent=1))
