# scout233: outcome test of #232 (Yushkov 2612.08019): does model edge beat the Kalshi mid on settled legs, by book width and lead? read-only, exploratory
import json, numpy as np, collections
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=r['result']
P('settled tickers',len(res))
seen=set(); rows=[]
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); a,b,p=r.get('ask'),r.get('bid'),r.get('cal_p')
    if tk not in res or a is None or b is None or p is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0: continue
    w=a-b; wb='tight' if w<=0.015 else ('wide' if w>=0.035 else 'mid')
    lb='>=18h' if lead>=18 else ('<6h' if lead<6 else '6-18h')
    key=(tk,r.get('side'),wb,lb)
    if key in seen: continue  # one row per ticker-side per bucket (first logged)
    seen.add(key)
    y=1 if res[tk]==r.get('side') else 0
    m=min(max((a+b)/2,0.01),0.99)
    rows.append((r.get('sport'),r.get('market'),wb,lb,m,min(max(p,0.01),0.99),y))
P('rows',len(rows))
lg=lambda x: np.log(x/(1-x))
def ll(p,y): p=np.clip(p,1e-4,1-1e-4); return float(-(y*np.log(p)+(1-y)*np.log(1-p)).mean())
def logit_fit(X,y,it=50):
    bta=np.zeros(X.shape[1])
    for _ in range(it):
        q=1/(1+np.exp(-X@bta)); W=q*(1-q); H=X.T@(X*W[:,None])+1e-6*np.eye(X.shape[1]); bta+=np.linalg.solve(H,X.T@(y-q))
    q=1/(1+np.exp(-X@bta)); W=q*(1-q); cov=np.linalg.inv(X.T@(X*W[:,None])+1e-6*np.eye(X.shape[1]))
    return bta,np.sqrt(np.diag(cov))
groups=collections.defaultdict(list)
for r in rows:
    groups[(f'{r[0]}/{r[1]}',r[2],r[3])].append(r); groups[(f'{r[0]}/{r[1]}','ALL','ALL')].append(r); groups[('ALL',r[2],r[3])].append(r); groups[('ALL',r[2],'ALL')].append(r); groups[('ALL','ALL',r[3])].append(r)
for k in sorted(groups):
    v=groups[k]
    if len(v)<200: continue
    m=np.array([x[4] for x in v]); p=np.array([x[5] for x in v]); y=np.array([x[6] for x in v],float)
    X=np.c_[np.ones(len(v)),lg(m),lg(p)-lg(m)]
    b,se=logit_fit(X,y)
    hi=p>=0.8
    P(f'{k[0]:24s} width={k[1]:5s} lead={k[2]:5s} n={len(v):5d} LL mid {ll(m,y):.4f} cal_p {ll(p,y):.4f} | g(edge logit) {b[2]:+.3f} (se {se[2]:.3f}) b(mid) {b[1]:+.3f} | cal_p>=.80 n={hi.sum()} hit {y[hi].mean()*100 if hi.sum() else float("nan"):.1f}% mean cal_p {p[hi].mean()*100 if hi.sum() else float("nan"):.1f}% mean mid {m[hi].mean()*100 if hi.sum() else float("nan"):.1f}%')
open('research/web_scout/scout233_edge_outcomes_by_book.out.txt','w').write('\n'.join(out)+'\n')
