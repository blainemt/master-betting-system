# scout-2026-12-16-370: NFL head-referee total residual persistence (read-only, data/raw/nfl_games.csv)
import csv, collections, numpy as np
R=[x for x in csv.DictReader(open('data/raw/nfl_games.csv')) if x['game_type']=='REG' and x['total_line'] and x['total'] and x['result']!='' and x['referee']]
d=lambda x: float(x['total'])-float(x['total_line'])
print('games with ref', len(R), 'seasons', min(int(x['season']) for x in R), max(int(x['season']) for x in R))
def by(lo,hi):
    g=collections.defaultdict(list)
    for x in R:
        if lo<=int(x['season'])<=hi: g[x['referee']].append(d(x))
    return g
# season-to-season persistence, refs with >=10 games both seasons
xs=[];ys=[]
for s in range(2007,2026):
    A=by(s-1,s-1);B=by(s,s)
    for k in set(A)&set(B):
        if len(A[k])>=10 and len(B[k])>=10: xs.append(np.mean(A[k]));ys.append(np.mean(B[k]))
xs=np.array(xs);ys=np.array(ys)
print('season->season pairs',len(xs),'corr',round(np.corrcoef(xs,ys)[0,1],3),'slope',round(np.polyfit(xs,ys,1)[0],3))
# rolling: prior 3 seasons ref mean (>=30 games) -> current season game residual
for lo,hi,lab in ((2010,2020,'2010-20'),(2021,2025,'2021-25'),(2026,2026,'2026')):
    P=[];Y=[]
    for x in R:
        s=int(x['season'])
        if not lo<=s<=hi: continue
        g=by(s-3,s-1).get(x['referee'],[])
        if len(g)>=30: P.append(np.mean(g)); Y.append(d(x))
    P=np.array(P);Y=np.array(Y)
    b=np.polyfit(P,Y,1)[0]; r=Y-np.polyval(np.polyfit(P,Y,1),P); se=np.sqrt(r.var()/((P-P.mean())**2).sum())
    q=np.quantile(P,[0.2,0.8]); hi_=Y[P>=q[1]]; lo_=Y[P<=q[0]]
    ov=lambda v: round((v>0).sum()/max(1,(v!=0).sum()),3)
    print(lab,'n',len(Y),'slope',round(b,3),'se',round(se,3),'sd prior',round(P.std(),2),'| top20% refs resid',round(hi_.mean(),2),'over%',ov(hi_),'| bottom20%',round(lo_.mean(),2),'over%',ov(lo_))
