"""Grade secondary Nov 11 PT NHL set (frozen 2026-11-10 08:22 PT) on ESPN finals. Fresh arm lacks Nov 10 results; report separately."""
import json, math, random
T={'401892690':11,'401892691':4,'401892692':5,'401892693':8,'401892694':6,'401892695':5}  # ESPN final totals, fetched 2026-11-11 ~22:06 PT
d=json.load(open('frozen.json'))
ll=lambda p,y:-math.log(min(max(p if y else 1-p,1e-6),1))
G={}
for r in d['rows']:
    e=str(r['event_id'])
    if e not in T or r['market_mid'] is None: continue
    y=int(T[e]>r['line'])
    G.setdefault(e,[]).append({a:(ll(r[k],y),(r[k]-y)**2) for a,k in (('stale','p_stale'),('fresh','p_fresh'),('mkt','market_mid'))})
gw=lambda a,i:sum(sum(x[a][i] for x in v)/len(v) for v in G.values())/len(G)
def boot(a,b):
    gs=list(G);random.seed(7);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];bs.append(sum(sum(x[a][0]-x[b][0] for x in G[g])/len(G[g]) for g in s)/len(s))
    bs.sort();return [round(bs[50],4),round(bs[1949],4)]
out=dict(n=sum(map(len,G.values())),games=len(G),LL={a:round(gw(a,0),4) for a in ('stale','fresh','mkt')},Brier={a:round(gw(a,1),4) for a in ('stale','fresh','mkt')},fresh_minus_stale=boot('fresh','stale'),fresh_minus_mkt=boot('fresh','mkt'))
out['success']=out['LL']['fresh']<out['LL']['stale'] and out['LL']['fresh']<out['LL']['mkt']
json.dump(out,open('grade_secondary.json','w'),indent=1);print(json.dumps(out,indent=1))
