import json,numpy as np,collections
rng=np.random.default_rng(20261128)
d=json.load(open('../strategy_lab/real_legs_graded.json'))
seen={}
for l in d:
    if l.get('hit') in (0,1) and l.get('p') is not None and l.get('ask') and 0<l['ask']<1: seen[(l['date'],l['ticker'],l['side'])]=l
rows=list(seen.values())
G=('GAME','SPREAD','TOTAL')
def fam(t): return 'game' if any(k in t.split('-')[0] for k in G) else 'prop'
for sp in ('nba','nhl','nfl'):
  for f in ('game','prop'):
    s=[r for r in rows if r['sport']==sp and fam(r['ticker'])==f]
    if len(s)<25: print(sp,f,len(s)); continue
    p=np.array([r['p'] for r in s]);a=np.array([r['ask'] for r in s]);y=np.array([r['hit'] for r in s],float);dt=np.array([r['date'] for r in s])
    ds=sorted(set(dt)); per=np.array([[(dt==u).sum(),(((p-y)**2)[dt==u]).sum(),(((a-y)**2)[dt==u]).sum()] for u in ds]); out=[]
    for _ in range(2000):
        i=rng.integers(0,len(ds),len(ds)); t=per[i].sum(0); out.append((t[1]-t[2])/t[0])
    t=per.sum(0)
    print(sp,f,'n',len(s),'dates',len(ds),'hit',y.mean().round(3),'p',p.mean().round(3),'ask',a.mean().round(3),'brier raw',((p-y)**2).mean().round(4),'ask',((a-y)**2).mean().round(4),'d',round((t[1]-t[2])/t[0],4),np.percentile(out,[2.5,97.5]).round(4))
