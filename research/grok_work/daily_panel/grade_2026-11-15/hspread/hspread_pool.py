"""H_SPREAD prereg stat (PREREG_SPREAD_2026-11-14): NO-side SPREAD rule legs, mean(hit-ask), game-cluster bootstrap 4000 seed 14. Nov 15 rows restricted to games starting after capture (score.py now=capture)."""
import json,random
def stat(rows):
    G={}
    for r in rows:G.setdefault(r['game'],[]).append(r['hit']-r['ask'])
    gs=list(G);n=len(rows);random.seed(14);bs=[]
    for _ in range(4000):
        s=[random.choice(gs) for _ in gs];v=[z for g in s for z in G[g]];bs.append(sum(v)/len(v))
    bs.sort();return dict(n=n,games=len(gs),hit=round(sum(r['hit'] for r in rows)/n,3),ask=round(sum(r['ask'] for r in rows)/n,3),hit_minus_ask=round(sum(r['hit']-r['ask'] for r in rows)/n,4),ci=[round(bs[100],4),round(bs[3899],4)])
f=lambda p:[dict(r,day=p) for r in json.load(open(p))['rows'] if r['side']=='no' and r['market']=='SPREAD']
a=f('../../grade_2026-11-14/hspread/rep_nov14.json');b=f('rep_nov15.json')
out=dict(nov14=stat(a),nov15=stat(b) if b else None,pooled=stat(a+b))
json.dump(out,open('hspread_pool_1114_1115.json','w'),indent=1);print(json.dumps(out))
