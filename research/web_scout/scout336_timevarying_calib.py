# scout336: time-varying (recency-weighted) Platt recalibration of cal_p, after Wu & Griffin arXiv 2611.19452.
# Per-sport Platt on logit(cal_p); weights decay by tip-date age (half-life h days). Walk-forward by tip date. read-only, exploratory.
import json, math, numpy as np
from datetime import datetime, date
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
    y=1 if res[x['ticker']]==x['side'] else 0
    p=min(max(float(x['cal_p']),0.005),0.995)
    mid=(float(x['ask'])+float(x['bid']))/2 if x.get('ask') is not None and x.get('bid') is not None else None
    rows.append(dict(sport=x['sport'],date=x['tip'][:10],game=x.get('game_id') or x.get('event'),p=p,y=y,mid=mid,ask=x.get('ask')))
P('near-tip settled legs:',len(rows))
lg=lambda p: math.log(p/(1-p))
def fit(X,y,w,lam=1.0):
    th=np.array([0.0,1.0])
    for _ in range(40):
        q=1/(1+np.exp(-(th[0]+th[1]*X)))
        g=np.array([np.sum(w*(q-y)),np.sum(w*(q-y)*X)])+lam*(th-[0,1])
        v=w*q*(1-q); H=np.array([[v.sum(),(v*X).sum()],[(v*X).sum(),(v*X*X).sum()]])+lam*np.eye(2)
        st=np.linalg.solve(H,g); th=th-st
        if np.abs(st).max()<1e-8: break
    return th
D=lambda s: date.fromisoformat(s)
P('daily hit-cal by sport (cal>=0.75):')
dates=sorted(set(r['date'] for r in rows))
for s in sorted(set(r['sport'] for r in rows)):
    line=[]
    for d in dates:
        q=[r['y']-r['p'] for r in rows if r['sport']==s and r['date']==d and r['p']>=0.75]
        line.append(f"{d[5:]}:{np.mean(q):+.3f}({len(q)})" if len(q)>=30 else f"{d[5:]}:-")
    P(' ',s,' '.join(line))
HL=[None,1,2,4]
recs=[]
for d in dates[2:]:
    te=[r for r in rows if r['date']==d]
    o_by={}
    for s in set(r['sport'] for r in te):
        tr=[r for r in rows if r['date']<d and r['sport']==s]
        if len(tr)<100: continue
        X=np.array([lg(r['p']) for r in tr]); Y=np.array([r['y'] for r in tr],float)
        age=np.array([(D(d)-D(r['date'])).days for r in tr],float)
        for h in HL:
            w=np.ones_like(age) if h is None else 0.5**((age-1)/h)
            o_by[(s,h)]=fit(X,Y,w)
    for r in te:
        o=dict(r); o['cal']=r['p']; x=lg(r['p'])
        for h in HL:
            th=o_by.get((r['sport'],h))
            o['h'+str(h)]=r['p'] if th is None else 1/(1+math.exp(-(th[0]+th[1]*x)))
        recs.append(o)
names=['cal']+['h'+str(h) for h in HL]
def ll(p,y): p=min(max(p,1e-4),1-1e-4); return -(y*math.log(p)+(1-y)*math.log(1-p))
P('walk-forward legs',len(recs),'test dates',dates[2:],' (hNone = equal weights, hK = half-life K days)')
for lab,sel in [('ALL',recs),('cal>=0.75',[o for o in recs if o['cal']>=0.75])]:
    P(lab,'n',len(sel))
    for a in names: P(f"  {a:6s} ll {np.mean([ll(o[a],o['y']) for o in sel]):.4f} hit-p {np.mean([o['y']-o[a] for o in sel]):+.4f}")
    m=[o for o in sel if o['mid'] is not None]; P(f"  mid    ll {np.mean([ll(o['mid'],o['y']) for o in m]):.4f}")
P('by sport, cal>=0.75: ll per arm')
for s in sorted(set(o['sport'] for o in recs)):
    q=[o for o in recs if o['sport']==s and o['cal']>=0.75]
    if len(q)<50: continue
    P(f"  {s:6s} n {len(q)} "+' '.join(f"{a} {np.mean([ll(o[a],o['y']) for o in q]):.4f}" for a in names))
P('own >=0.80 set per arm: n, hit-p (game se), hit-ask')
for a in names:
    sel=[o for o in recs if o[a]>=0.80]; g={}
    for o in sel: g.setdefault(o['game'],[]).append(o['y']-o[a])
    gv=np.array([sum(v) for v in g.values()]); se=math.sqrt(len(gv)*np.var(gv))/len(sel)
    P(f"  {a:6s} n {len(sel)} hit {np.mean([o['y'] for o in sel]):.3f} hit-p {np.mean([o['y']-o[a] for o in sel]):+.4f} (se {se:.4f}) hit-ask {np.mean([o['y']-float(o['ask']) for o in sel if o['ask'] is not None]):+.4f}")
open('research/web_scout/scout336_timevarying_calib.out.txt','w').write('\n'.join(out)+'\n')
