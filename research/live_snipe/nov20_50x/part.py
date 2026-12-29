import json, math, itertools
C=json.load(open('cands.json'))
AV2={'Ziaire Williams','Jaxson Hayes','Kelly Oubre Jr.','Jalen Smith','Peyton Watson','Andrew Nembhard','Braden Smith','Ronald Holland II','Steven Adams','Alperen Sengun','Alex Caruso',"De'Andre Hunter",'Precious Achiuwa','Kingston Flemings'}
def ok(c): return (c['status']=='active' and c['ask']>=0.75 and c['hit_prob']>=0.75 and c['gap']<0.08 and c['ask']-c['bid']<=0.06 and not c['inj'] and c['ask']<=0.97 and c['player'] not in AV2 and c['core'] is not False)
best={}
for c in C:
    if not ok(c): continue
    k=(c['game'],c['player'])
    if k not in best or c['ask']<best[k]['ask']: best[k]=c
games=sorted({c['game'] for c in C}, key=lambda g: next(c['start_utc'] for c in C if c['game']==g))
gp={g:sum(-math.log(c['ask']) for (gg,_),c in best.items() if gg==g) for g in games}
for g in games: print(g, round(math.exp(gp[g]),2), sum(1 for k in best if k[0]==g))
bestp=None
for a in itertools.combinations(games,3):
    rest=[g for g in games if g not in a]
    for b in itertools.combinations(rest,3):
        cc=tuple(g for g in rest if g not in b)
        if games[0] not in a: continue
        if min(a+b+cc and [1]) is None: pass
        vals=[sum(gp[g] for g in x) for x in (a,b,cc)]
        sc=min(vals)
        if bestp is None or sc>bestp[0]: bestp=(sc,a,b,cc,[round(math.exp(v),1) for v in vals])
print(bestp)
json.dump(dict(groups=[list(bestp[1]),list(bestp[2]),list(bestp[3])],legs={f'{g}|{p}':c for (g,p),c in best.items()}),open('partition.json','w'),default=str)
