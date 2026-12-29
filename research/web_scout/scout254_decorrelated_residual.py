# scout254: decorrelated (market-offset) residual model per Hubacek & Sir 2020 (arXiv 2010.12508): predict hit with logit(mid) as offset and ONLY market/structure features (no cal_p). fit first 3 settle days, test last 3. read-only, exploratory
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
    if tk not in res or a is None or b is None or a<=b or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k]['lead']:
        last[k]=dict(lead=lead,a=a,b=b,y=1 if res[tk][0]==r.get('side') else 0,day=res[tk][1][:10],sport=r.get('sport'),side=r.get('side'),mkt=str(r.get('market')),game=tk.split('-')[1] if '-' in tk else tk)
rows=[x for x in last.values() if 0.03<(x['a']+x['b'])/2<0.97]
clip=lambda p:np.clip(p,0.005,0.995); lg=lambda p:np.log(clip(p)/(1-clip(p)))
a=np.array([x['a'] for x in rows]); b=np.array([x['b'] for x in rows]); sp=a-b; mid=(a+b)/2; y=np.array([x['y'] for x in rows],float)
madj=np.where(sp>=0.025,b+0.85*sp,mid)
days=np.array([x['day'] for x in rows]); ud=sorted(set(days)); tr=np.isin(days,ud[:3]); te=~tr
mk=[x['mkt'] for x in rows]; top=[m for m,_ in sorted(((m,mk.count(m)) for m in set(mk)),key=lambda t:-t[1])[:6]]
P('legs',len(rows),'train',ud[:3],tr.sum(),'test',ud[3:],te.sum(),'top markets',top)
F={'slope_logit_mid':lg(mid),'yes_side':np.array([x['side']=='yes' for x in rows],float),'wide>=2.5c':(sp>=0.025).astype(float),
   'nba':np.array([x['sport']=='nba' for x in rows],float),'nhl':np.array([x['sport']=='nhl' for x in rows],float),
   'favside(mid>=.5)':(mid>=0.5).astype(float),'yes_x_fav':np.array([x['side']=='yes' for x in rows],float)*(mid>=0.5)}
for m in top[1:]: F['mkt='+m]=np.array([v==m for v in mk],float)
names=list(F); X=np.column_stack([F[n] for n in names]); off=lg(mid)
def fit(X,y,off,lam=2.0,it=60):
    Xb=np.column_stack([np.ones(len(X)),X]); w=np.zeros(Xb.shape[1])
    for _ in range(it):
        p=1/(1+np.exp(-(off+Xb@w))); W=p*(1-p)+1e-9; H=Xb.T@(Xb*W[:,None])+lam*np.eye(len(w)); w+=np.linalg.solve(H,Xb.T@(y-p)-lam*w)
    return w
pr=lambda w,X,off:1/(1+np.exp(-(off+np.column_stack([np.ones(len(X)),X])@w)))
LL=lambda p,y:-np.mean(y*np.log(clip(p))+(1-y)*np.log(1-clip(p)))
w=fit(X[tr],y[tr],off[tr]); pt=pr(w,X[te],off[te])
P('weights (offset logit mid; slope term is extra on top of 1):'); P('  intercept',round(w[0],3))
for n,v in zip(names,w[1:]): P(f'  {n:24s} {v:+.3f}')
P(f'test LL mid {LL(mid[te],y[te]):.4f} | mid_adj #238 {LL(madj[te],y[te]):.4f} | residual model {LL(pt,y[te]):.4f}')
# paired per-game bootstrap of LL difference vs mid
g=np.array([x['game'] for x in rows])[te]; d=(-(y[te]*np.log(clip(pt))+(1-y[te])*np.log(1-clip(pt))))-(-(y[te]*np.log(clip(mid[te]))+(1-y[te])*np.log(1-clip(mid[te]))))
ug=np.unique(g); gi={u:i for i,u in enumerate(ug)}; idx=np.array([gi[v] for v in g]); gs=np.bincount(idx,d); gn=np.bincount(idx)
rng=np.random.default_rng(0); bs=[]
for _ in range(1000):
    s=rng.integers(0,len(ug),len(ug)); bs.append(gs[s].sum()/gn[s].sum())
P(f'  LL diff model-mid {d.mean():+.4f}, game-boot 90% CI [{np.percentile(bs,5):+.4f},{np.percentile(bs,95):+.4f}] over {len(ug)} test games')
P('selection on test: legs with p>=0.80 (hit - ask):')
for k,pv in (('mid',mid[te]),('residual model',pt)):
    s=pv>=0.80; P(f'  {k:16s} n={s.sum():5d} hit {100*y[te][s].mean():5.1f} ask {100*a[te][s].mean():5.1f} mid {100*mid[te][s].mean():5.1f} hit-ask {100*(y[te][s].mean()-a[te][s].mean()):+5.1f}')
s=(mid[te]>=0.75)
q=pt[s]-mid[te][s]; hi=q>=np.percentile(q,75); lo=q<=np.percentile(q,25)
for k,m in (('top quartile residual',hi),('bottom quartile residual',lo)):
    P(f'  mid>=0.75, {k:26s} n={m.sum():4d} hit {100*y[te][s][m].mean():5.1f} mid {100*mid[te][s][m].mean():5.1f} ask {100*a[te][s][m].mean():5.1f} hit-ask {100*(y[te][s][m].mean()-a[te][s][m].mean()):+5.1f}')
open('research/web_scout/scout254_decorrelated_residual.out.txt','w').write('\n'.join(out)+'\n')

gg=np.array([x['game'] for x in rows])[te][s]
for k,m in (('top',hi),('bottom',lo)):
    r=(y[te][s][m]-a[te][s][m]); gm=gg[m]; u=np.unique(gm); se=np.sqrt(sum(r[gm==v].sum()**2 for v in u))/len(r)
    P(f'  {k} quartile hit-ask game-clustered se {100*se:.1f} pp, games {len(u)}')
open('research/web_scout/scout254_decorrelated_residual.out.txt','w').write('\n'.join(out)+'\n')

