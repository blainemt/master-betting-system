# scout335: hierarchical (graph-regularized) Platt recalibration of cal_p, after Kei et al. arXiv 2612.17083.
# Nodes = sport x market x side, parent = sport, root = all. Walk-forward by tip date (fit on earlier dates only).
# read-only: research/forward_tracker/log.jsonl + results.jsonl. exploratory.
import json, math, numpy as np
from datetime import datetime, timedelta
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
    r=res[x['ticker']]; y=1 if (r==x['side']) else 0
    p=min(max(float(x['cal_p']),0.005),0.995)
    mid=None
    if x.get('ask') is not None and x.get('bid') is not None: mid=(float(x['ask'])+float(x['bid']))/2
    rows.append(dict(sport=x['sport'],node=f"{x['sport']}|{x['market']}|{x['side']}",date=x['tip'][:10],game=x.get('game_id') or x.get('event'),p=p,y=y,mid=mid,ask=x.get('ask')))
P('near-tip settled legs:',len(rows),'dates',min(r['date'] for r in rows),'-',max(r['date'] for r in rows))
lg=lambda p: math.log(p/(1-p))
def fit(X,y,prior,lam):
    th=np.array(prior,float)
    for _ in range(30):
        z=th[0]+th[1]*X; q=1/(1+np.exp(-z))
        g=np.array([np.sum(q-y),np.sum((q-y)*X)])+lam*(th-prior)
        w=q*(1-q); H=np.array([[w.sum(),(w*X).sum()],[(w*X).sum(),(w*X*X).sum()]])+lam*np.eye(2)+1e-9*np.eye(2)
        st=np.linalg.solve(H,g); th=th-st
        if np.abs(st).max()<1e-8: break
    return th
dates=sorted(set(r['date'] for r in rows))
arms={'cal':[],'pooled':[],'node':[],'h3':[],'h30':[],'h300':[]}
recs=[]
for d in dates[2:]:
    tr=[r for r in rows if r['date']<d]; te=[r for r in rows if r['date']==d]
    if not te: continue
    X=np.array([lg(r['p']) for r in tr]); Y=np.array([r['y'] for r in tr],float)
    root=fit(X,Y,[0,1],1e-6)
    sp={}; nd={}
    for lam in (3,30,300):
        for s in set(r['sport'] for r in tr):
            m=np.array([r['sport']==s for r in tr]); sp[(s,lam)]=fit(X[m],Y[m],root,lam)
        for n in set(r['node'] for r in tr):
            m=np.array([r['node']==n for r in tr]); s=n.split('|')[0]; nd[(n,lam)]=fit(X[m],Y[m],sp[(s,lam)],lam)
    nraw={}
    for n in set(r['node'] for r in tr):
        m=np.array([r['node']==n for r in tr])
        nraw[n]=fit(X[m],Y[m],[0,1],1e-6) if m.sum()>=30 else None
    for r in te:
        x=lg(r['p']); s=r['sport']; n=r['node']
        def pr(th): return 1/(1+math.exp(-(th[0]+th[1]*x)))
        o=dict(r); o['cal']=r['p']; o['pooled']=pr(root)
        o['node']=pr(nraw[n]) if nraw.get(n) is not None else pr(root)
        for lam in (3,30,300):
            th=nd.get((n,lam)) if (n,lam) in nd else sp.get((s,lam),root)
            o['h%d'%lam]=pr(th)
        recs.append(o)
P('walk-forward test legs:',len(recs),'test dates',dates[2:])
def ll(p,y): p=min(max(p,1e-4),1-1e-4); return -(y*math.log(p)+(1-y)*math.log(1-p))
names=['cal','pooled','node','h3','h30','h300']
P('ALL legs: log loss / brier')
for a in names:
    P(f"  {a:6s} ll {np.mean([ll(o[a],o['y']) for o in recs]):.4f} brier {np.mean([(o[a]-o['y'])**2 for o in recs]):.4f}")
m=[o for o in recs if o['mid'] is not None]
P(f"  mid    ll {np.mean([ll(o['mid'],o['y']) for o in m]):.4f} (n={len(m)})")
def seg(sel,lab):
    if len(sel)<20: return
    hit=np.mean([o['y'] for o in sel]); games={}
    for o in sel: games.setdefault(o['game'],[]).append(o)
    return hit,len(sel),len(games)
P('Each arm own >=0.80 set: n, games, hit, mean p, hit-p (game-cluster se), hit-ask')
for a in names:
    sel=[o for o in recs if o[a]>=0.80]
    if not sel: continue
    g={}
    for o in sel: g.setdefault(o['game'],[]).append(o['y']-o[a])
    gv=np.array([sum(v) for v in g.values()]); se=math.sqrt(len(gv)*np.var(gv))/len(sel)
    asks=[o['y']-float(o['ask']) for o in sel if o['ask'] is not None]
    P(f"  {a:6s} n {len(sel)} games {len(g)} hit {np.mean([o['y'] for o in sel]):.3f} p {np.mean([o[a] for o in sel]):.3f} hit-p {np.mean([o['y']-o[a] for o in sel]):+.4f} (se {se:.4f}) hit-ask {np.mean(asks):+.4f} ll {np.mean([ll(o[a],o['y']) for o in sel]):.4f}")
P('Outcome-region log loss on legs where cal>=0.75 (same legs for all arms):')
sel=[o for o in recs if o['cal']>=0.75]
for a in names: P(f"  {a:6s} n {len(sel)} ll {np.mean([ll(o[a],o['y']) for o in sel]):.4f} hit-p {np.mean([o['y']-o[a] for o in sel]):+.4f}")
P('By sport, cal>=0.75 legs: hit-cal vs hit-h30, ll cal vs h30')
for s in sorted(set(o['sport'] for o in sel)):
    q=[o for o in sel if o['sport']==s]
    if len(q)<50: continue
    P(f"  {s:6s} n {len(q)} hit-cal {np.mean([o['y']-o['cal'] for o in q]):+.4f} hit-h30 {np.mean([o['y']-o['h30'] for o in q]):+.4f} ll cal {np.mean([ll(o['cal'],o['y']) for o in q]):.4f} h30 {np.mean([ll(o['h30'],o['y']) for o in q]):.4f} pooled {np.mean([ll(o['pooled'],o['y']) for o in q]):.4f} node {np.mean([ll(o['node'],o['y']) for o in q]):.4f}")
P('nodes in last training set:',len(set(r['node'] for r in rows)))
open('research/web_scout/scout335_hier_calib.out.txt','w').write('\n'.join(out)+'\n')
