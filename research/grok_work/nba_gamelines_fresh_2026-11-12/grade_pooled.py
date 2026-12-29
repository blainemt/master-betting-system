"""Pooled Nov 11 (10 games) + Nov 12 (4 games) per PREREG.md: same grade.py method (game-clustered mean LL, 5000 bootstrap, seed 0).
Only change vs grade.py: rows read from both frozen.json files; game keys prefixed by date. No refits."""
import json,math,random
rows=[]
for d,f in (('11-11','../nba_gamelines_fresh_2026-11-11/frozen.json'),('11-12','frozen.json')):
    rows+=json.load(open(f))['rows']
tot={};status={}
for eid in sorted(set(r['event_id'] for r in rows)):
    d=json.load(open(f'../../../data/raw/nba_v2/box/{eid}.json'))
    c=d['header']['competitions'][0]
    status[eid]=c.get('status',{}).get('type',{}).get('completed')
    tot[eid]=sum(float(x['score']) for x in c['competitors'])
def ll(p,y):
    p=min(max(p,1e-4),1-1e-4);return -(y*math.log(p)+(1-y)*math.log(1-p))
g={}
for r in rows:
    if not status[r['event_id']]: continue
    y=1 if tot[r['event_id']]>r['strike'] else 0
    g.setdefault(r['event_id'],[]).append((ll(r['p_fresh'],y),ll(r['p_stale'],y),ll(r['market_mid'],y),(r['p_fresh']-y)**2,(r['p_stale']-y)**2,(r['market_mid']-y)**2))
games=list(g);gm={k:[sum(c[i] for c in v)/len(v) for i in range(6)] for k,v in g.items()}
mean=lambda ks,i:sum(gm[k][i] for k in ks)/len(ks)
res={'n_games':len(games),'n_contracts':sum(len(v) for v in g.values()),'incomplete':[k for k in status if not status[k]],
 'LL':{'fresh':mean(games,0),'stale':mean(games,1),'market':mean(games,2)},'Brier':{'fresh':mean(games,3),'stale':mean(games,4),'market':mean(games,5)}}
random.seed(0);B={'fresh-stale':[], 'fresh-market':[]}
for _ in range(5000):
    s=[random.choice(games) for _ in games]
    B['fresh-stale'].append(mean(s,0)-mean(s,1));B['fresh-market'].append(mean(s,0)-mean(s,2))
for k,v in B.items():
    v.sort();res['CI_'+k]=[v[125],v[4875]]
res['pass']=res['CI_fresh-stale'][1]<0 and res['CI_fresh-market'][1]<0
res['secondary_hygiene_pass']=res['CI_fresh-stale'][1]<0
json.dump(res,open('grade_pooled.json','w'),indent=1);print(json.dumps(res,indent=1))
