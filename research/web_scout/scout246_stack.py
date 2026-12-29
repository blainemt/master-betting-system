# scout246: near-tip logit stacking of Kalshi market p (spread-adjusted, #238) and our cal_p; fit on first 3 settle days, test on last 3. read-only, exploratory
import json, numpy as np
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=(r['result'],r.get('settled',''))
last={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); a,b=r.get('ask'),r.get('bid')
    if tk not in res or a is None or b is None or a<=b or r.get('cal_p') is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]:
        last[k]=(lead,a,b,r['cal_p'],r.get('model_p') or r['cal_p'],1 if res[tk][0]==r.get('side') else 0,res[tk][1][:10],r.get('sport'))
rows=[x for x in last.values() if 0.02<x[3]<0.995]
clip=lambda p:np.clip(p,0.005,0.995); lg=lambda p:np.log(clip(p)/(1-clip(p)))
a=np.array([x[1] for x in rows]); b=np.array([x[2] for x in rows]); sp=a-b
mid=(a+b)/2; madj=np.where(sp>=0.025,b+0.85*sp,mid)
cal=np.array([x[3] for x in rows]); mod=np.array([x[4] for x in rows]); y=np.array([x[5] for x in rows],float)
days=np.array([x[6] for x in rows]); ud=sorted(set(days)); tr=np.isin(days,ud[:3]); te=~tr
P('legs',len(rows),'train days',ud[:3],'n',tr.sum(),'| test days',ud[3:],'n',te.sum())
def fit(X,y,it=50):
    X=np.column_stack([np.ones(len(X)),X]); w=np.zeros(X.shape[1])
    for _ in range(it):
        p=1/(1+np.exp(-X@w)); W=p*(1-p)+1e-9; H=X.T@(X*W[:,None])+1e-6*np.eye(len(w)); w+=np.linalg.solve(H,X.T@(y-p))
    return w
pr=lambda w,X:1/(1+np.exp(-(np.column_stack([np.ones(len(X)),X])@w)))
LL=lambda p,y:-np.mean(y*np.log(clip(p))+(1-y)*np.log(1-clip(p)))
cands={'mid':mid,'mid_adj(#238)':madj,'cal_p':cal,'model_p':mod,'half-shrunk cal (#245)':np.where(abs(cal-mod)>0.03,mod+0.5*(cal-mod),cal),'min(cal,madj) (#240)':np.minimum(cal,madj)}
for k,v in cands.items(): P(f'  test LL {k:26s} {LL(v[te],y[te]):.4f}')
X=np.column_stack([lg(madj),lg(cal)]); w=fit(X[tr],y[tr]); pt=pr(w,X[te])
P(f'  stack fit (intercept, logit madj, logit cal): {np.round(w,3).tolist()} -> test LL {LL(pt,y[te]):.4f}')
w2=fit(X[te],y[te]); P(f'  same stack fit on test days (stability): {np.round(w2,3).tolist()}')
for s in ('ncaab','nba','nhl'):
    m=np.array([x[7]==s for x in rows])
    if (m&tr).sum()>200: P(f'  {s}: stack w {np.round(fit(X[m&tr],y[m&tr]),3).tolist()} n_train={(m&tr).sum()}; test LL mid_adj {LL(madj[m&te],y[m&te]):.4f} cal {LL(cal[m&te],y[m&te]):.4f} stack {LL(pr(w,X[m&te]),y[m&te]):.4f}')
P('test calibration at >=0.80 for each estimator (hit - mean p):')
for k,v in list(cands.items())+[('stack',None)]:
    pv=pt if v is None else v[te]; s=pv>=0.80
    P(f'  {k:26s} n={s.sum():5d} hit {100*y[te][s].mean():5.1f} p {100*pv[s].mean():5.1f} gap {100*(y[te][s].mean()-pv[s].mean()):+5.1f}')
open('research/web_scout/scout246_stack.out.txt','w').write('\n'.join(out)+'\n')
