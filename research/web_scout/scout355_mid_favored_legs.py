# scout355: legs the Kalshi mid rates >=0.80 but cal_p rates 3pp+ lower (follow-up to scout354). Read-only, exploratory.
# from scout354: sorting vs calibration (after Krishnan et al. arXiv 2612.19068): Murphy decomposition of cal_p vs Kalshi mid, walk-forward isotonic, within-game error correlation. Read-only, exploratory. Loader copied from scout349.
import json, math, numpy as np
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00'))
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('status') in ('finalized','settled') and x.get('result') in ('yes','no'): res[x['ticker']]=x['result']
last={}
for l in open('research/forward_tracker/log.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('src')!='live' or x.get('cal_p') is None or x.get('ticker') not in res: continue
    try: lead=(T(x['tip'])-T(x['logged_at'])).total_seconds()/3600
    except: continue
    if lead<0 or lead>3: continue
    k=x['leg']
    if k not in last or x['logged_at']>last[k]['logged_at']: last[k]=x
rows=[]
for k,x in last.items():
    rows.append(dict(sport=x['sport'],market=x['market'],cm=x.get('cal_method'),cal_n=x.get('cal_n'),date=x['tip'][:10],game=x.get('game_id') or x.get('event'),
      p=min(max(float(x['cal_p']),0.005),0.995),y=1 if res[x['ticker']]==x['side'] else 0,ask=x.get('ask'),bid=x.get('bid')))
P('legs',len(rows))
lg=lambda p: math.log(p/(1-p))
def fit(X,y,lam=1.0):
    th=np.array([0.0,1.0])
    for _ in range(40):
        q=1/(1+np.exp(-(th[0]+th[1]*X)))
        g=np.array([np.sum(q-y),np.sum((q-y)*X)])+lam*(th-[0,1])
        v=q*(1-q); H=np.array([[v.sum(),(v*X).sum()],[(v*X).sum(),(v*X*X).sum()]])+lam*np.eye(2)
        st=np.linalg.solve(H,g); th=th-st
        if np.abs(st).max()<1e-8: break
    return th
def ll(p,y): p=min(max(p,1e-4),1-1e-4); return -(y*math.log(p)+(1-y)*math.log(1-p))

def cse(sel,key):
    g={}
    for o in sel: g.setdefault(o['game'],[]).append(o['y']-o[key])
    gv=np.array([sum(v) for v in g.values()]); return math.sqrt(len(gv)*np.var(gv))/len(sel)
for r in rows:
    r['mid']=min(max((float(r['ask'])+float(r['bid']))/2,0.005),0.995) if r['ask'] is not None and r['bid'] is not None else None
rows=[r for r in rows if r['mid'] is not None]
P('legs with mid',len(rows),'dates',min(r['date'] for r in rows),max(r['date'] for r in rows))
def murphy(q,k,nb=20):
    p=np.array([o[k] for o in q]); y=np.array([o['y'] for o in q]); yb=y.mean()
    edges=np.quantile(p,np.linspace(0,1,nb+1)); b=np.clip(np.searchsorted(edges,p,side='right')-1,0,nb-1)
    rel=res_=0.0
    for i in range(nb):
        m=b==i
        if m.sum()==0: continue
        rel+=m.sum()*(p[m].mean()-y[m].mean())**2; res_+=m.sum()*(y[m].mean()-yb)**2
    return np.mean((p-y)**2), rel/len(p), res_/len(p), yb*(1-yb)

P('scout355: mid-favored legs (mid>=0.80, mid-cal>=0.03): would the mid admit legs our model rejects?')
def row(lab,q):
    if len(q)<30: return
    P(f"  {lab:24s} n {len(q):5d} games {len(set(o['game'] for o in q)):4d} hit {np.mean([o['y'] for o in q]):.3f} cal {np.mean([o['p'] for o in q]):.3f} mid {np.mean([o['mid'] for o in q]):.3f} ask {np.mean([float(o['ask']) for o in q]):.3f} hit-mid {np.mean([o['y']-o['mid'] for o in q]):+.4f} (se {cse(q,'mid'):.4f}) hit-cal {np.mean([o['y']-o['p'] for o in q]):+.4f} hit-ask {np.mean([o['y']-float(o['ask']) for o in q]):+.4f} (se {cse([dict(o,a=float(o['ask'])) for o in q],'a'):.4f})")
mf=[o for o in rows if o['mid']>=0.80 and o['mid']-o['p']>=0.03]
ds=sorted(set(o['date'] for o in rows)); half=ds[len(ds)//2]
row('mid-fav all',mf); row('mid-fav cal<0.80',[o for o in mf if o['p']<0.80]); row('mid-fav cal<0.80 H1',[o for o in mf if o['p']<0.80 and o['date']<half]); row('mid-fav cal<0.80 H2',[o for o in mf if o['p']<0.80 and o['date']>=half])
for sp in sorted(set(o['sport'] for o in mf)):
    row('  '+sp+' cal<0.80',[o for o in mf if o['sport']==sp and o['p']<0.80])
mk={}
for o in mf:
    if o['p']<0.80: mk.setdefault(o['sport']+':'+str(o['market']),[]).append(o)
for k,q in sorted(mk.items(),key=lambda kv:-len(kv[1]))[:8]: row(k[:24],q)
for lo,hi in ((0.80,0.85),(0.85,0.90),(0.90,0.95),(0.95,1.0)):
    row(f'mid {lo:.2f}-{hi:.2f} cal<0.80',[o for o in mf if o['p']<0.80 and lo<=o['mid']<hi])
row('baseline agree mid>=0.80',[o for o in rows if o['mid']>=0.80 and abs(o['mid']-o['p'])<0.03])
open('research/web_scout/scout355_mid_favored_legs.out.txt','w').write('\n'.join(out)+'\n')
