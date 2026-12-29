# scout232: does model disagreement anticipate later Kalshi price moves, by book width and lead time? (Yushkov arXiv 2612.08019 split); read-only, exploratory
import json, numpy as np, collections
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def t(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
by=collections.defaultdict(list)
for line in open('data/leg_prob_sidecar.jsonl'):
    try: r=json.loads(line)
    except: continue
    if r.get('kind')!='snapshot' or r.get('backfilled'): continue
    a,b,p=r.get('ask'),r.get('bid'),r.get('cal_p')
    if a is None or b is None or p is None or not r.get('tip') or not r.get('snapshot_id'): continue
    try: lead=(t(r['tip'])-t(r['snapshot_id']))/3600
    except: continue
    if lead<=0: continue
    by[(r['ticker'],r['side'])].append((lead,(a+b)/2,a-b,p,r.get('sport'),r.get('market')))
rows=[]
for k,v in by.items():
    v.sort(key=lambda x:-x[0])
    last=v[-1]
    if last[0]>2.0: continue   # need a snapshot within 2h of tip as the 'later price'
    for i,(lead,mid,w,p,sp,mk) in enumerate(v[:-1]):
        if lead-last[0]<2 or i==0: continue
        rows.append((sp,mk,lead,mid,w,p,last[1]-mid,p-mid,mid-v[i-1][1]))
P('tickers',len(by),'pairs',len(rows))
A=np.array([(r[2],r[3],r[4],r[5],r[6],r[7],r[8]) for r in rows]); sp=np.array([f'{r[0]}/{r[1]}' for r in rows])
def fit(m,label):
    x=A[m]
    if len(x)<150: return
    X=np.c_[np.ones(len(x)),x[:,5]]; beta,res,_,_=np.linalg.lstsq(X,x[:,4],rcond=None)
    e=x[:,4]-X@beta; se=np.sqrt((e@e/(len(x)-2))/((x[:,5]-x[:,5].mean())**2).sum())
    X2=np.c_[np.ones(len(x)),x[:,5],x[:,6]]; b2=np.linalg.lstsq(X2,x[:,4],rcond=None)[0]
    P(f'  {label}: n={len(x)} pairs; controlled for last move: edge {b2[1]:+.3f} lastmove {b2[2]:+.3f}; beta(drift on edge) {beta[1]:+.3f} (se {se:.3f}, naive iid) mean|edge| {np.abs(x[:,5]).mean():.3f} mean drift {x[:,4].mean():+.4f}')
for s in sorted(set(sp)):
    m=sp==s
    P('== '+s)
    fit(m,'all')
    fit(m&(A[:,2]<=0.015),'tight book (ask-bid<=1c)')
    fit(m&(A[:,2]>=0.035),'wide book (ask-bid>=4c)')
    fit(m&(A[:,0]>=18),'lead >=18h')
    fit(m&(A[:,0]<6),'lead <6h')
open('research/web_scout/scout232_model_drift_by_book.out.txt','w').write('\n'.join(out)+'\n')
