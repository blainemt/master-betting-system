"""Same-team joint for safe-pool parlay legs (pre-stated 03:25 PT): pool = model side >=0.70, gap<0.10 (Nov 5/6/7/10 panels).
Pairs of legs from DIFFERENT players; pair types: same team / opponents same game / different games (control).
Stat: mean residual product (y1-m1)(y2-m2) (m = no-vig market side prob), averaged per player-pair first; game-cluster bootstrap CI.
Also split by direction (both overs / both unders / mixed). Criterion: same-team cov CI excludes 0 -> parlay builder needs same-team joint;
else independence is adequate at this sample. Also lift = mean(y1y2)/mean(m1m2)."""
import json,random,itertools,collections
exec(open('../overshift_logo/run.py').read().split("def fit(rows)")[0])
random.seed(7)
legs=[]
for d in D:
    for r in D[d]:
        for ps,ms,ys,side in ((r['p'],r['m'],r['y'],'over'),(1-r['p'],1-r['m'],1-r['y'],'under')):
            if ps>=0.70 and ps-ms<0.10: legs.append(dict(d=d,g=r['g'],team=r['team'],pl=r['player'],m=ms,y=ys,side=side))
bygame=collections.defaultdict(list)
for l in legs: bygame[(l['d'],l['g'])].append(l)
def pairstats(gkeys):
    acc=collections.defaultdict(lambda: collections.defaultdict(list))
    for k in gkeys:
        L=bygame[k]
        for a,b in itertools.combinations(L,2):
            if a['pl']==b['pl']: continue
            t='same_team' if a['team']==b['team'] else 'opp_team'
            dr='both_over' if a['side']==b['side']=='over' else 'both_under' if a['side']==b['side']=='under' else 'mixed'
            key=tuple(sorted((a['pl'],b['pl'])))+(k,)
            v=((a['y']-a['m'])*(b['y']-b['m']),a['y']*b['y'],a['m']*b['m'])
            for lab in (t,t+'|'+dr): acc[lab][key].append(v)
    out={}
    for lab,dd in acc.items():
        per=[[sum(x[i] for x in vs)/len(vs) for i in range(3)] for vs in dd.values()]
        n=len(per); out[lab]=(n,sum(p[0] for p in per)/n,sum(p[1] for p in per)/n,sum(p[2] for p in per)/n)
    return out
# cross-game control: random pairs of legs from different games same date
def crossgame(gkeys,N=20000):
    by_d=collections.defaultdict(list)
    for k in gkeys: by_d[k[0]]+=bygame[k]
    v=[]
    for d,L in by_d.items():
        if len({l['g'] for l in L})<2: continue
        for _ in range(N//4):
            a,b=random.sample(L,2)
            if a['g']==b['g']: continue
            v.append((a['y']-a['m'])*(b['y']-b['m']))
    return sum(v)/len(v) if v else None
G=list(bygame); base=pairstats(G); res={'legs':len(legs),'games':len(G),'crossgame_cov':round(crossgame(G),5)}
boot=collections.defaultdict(list)
for _ in range(500):
    s=[random.choice(G) for _ in G]
    # rekey duplicates
    for i,k in enumerate(s): bygame[('b%d'%i,k)] = bygame[k]
    bs=pairstats([('b%d'%i,k) for i,k in enumerate(s)])
    for i,k in enumerate(s): del bygame[('b%d'%i,k)]
    for lab,(n,c,yy,mm) in bs.items(): boot[lab].append(c)
for lab,(n,c,yy,mm) in sorted(base.items()):
    b=sorted(boot[lab]); lo,hi=b[int(.025*len(b))],b[int(.975*len(b))-1]
    res[lab]=dict(pairs=n,cov=round(c,5),ci=[round(lo,5),round(hi,5)],joint_hit=round(yy,4),mkt_product=round(mm,4))
res['criterion_sameteam_cov_ci_excludes_0']=not(res['same_team']['ci'][0]<=0<=res['same_team']['ci'][1])
json.dump(res,open('result.json','w'),indent=1);print(json.dumps(res,indent=1))
