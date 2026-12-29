# scout337: (a) outcome-conditional (region-restricted) Platt on cal_p, after Wessel & Allen arXiv 2610.10076; (b) calibration vs calibrator support cal_n.
# read-only, exploratory. Same leg set as scout335/336.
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
dates=sorted(set(r['date'] for r in rows)); recs=[]
for d in dates[2:]:
    te=[r for r in rows if r['date']==d]; th={}
    for s in set(r['sport'] for r in te):
        tr=[r for r in rows if r['date']<d and r['sport']==s]
        X=np.array([lg(r['p']) for r in tr]); Y=np.array([r['y'] for r in tr],float)
        th[(s,'glob')]=fit(X,Y) if len(tr)>=100 else None
        m=X>=lg(0.70)
        th[(s,'reg')]=fit(X[m],Y[m]) if m.sum()>=100 else None
    for r in te:
        o=dict(r); o['cal']=r['p']; x=lg(r['p'])
        for a in ('glob','reg'):
            t=th.get((r['sport'],a)); o[a]=r['p'] if t is None else 1/(1+math.exp(-(t[0]+t[1]*x)))
        if r['p']<0.70: o['reg']=o['cal']
        o['mid']=(float(r['ask'])+float(r['bid']))/2 if r['ask'] is not None and r['bid'] is not None else r['p']
        recs.append(o)
P('(a) walk-forward',len(recs),'legs; region fit uses only train legs with cal>=0.70; applied only to cal>=0.70')
sel=[o for o in recs if o['cal']>=0.75]
for a in ('cal','glob','reg','mid'): P(f"  cal>=0.75 n {len(sel)} {a:5s} ll {np.mean([ll(o[a],o['y']) for o in sel]):.4f} hit-p {np.mean([o['y']-o[a] for o in sel]):+.4f}")
for s in sorted(set(o['sport'] for o in sel)):
    q=[o for o in sel if o['sport']==s]
    P(f"  {s:6s} n {len(q)} "+' '.join(f"{a} {np.mean([ll(o[a],o['y']) for o in q]):.4f}" for a in ('cal','glob','reg')))
for a in ('cal','glob','reg'):
    q=[o for o in recs if o[a]>=0.80]
    P(f"  own>=0.80 {a:5s} n {len(q)} hit {np.mean([o['y'] for o in q]):.3f} hit-p {np.mean([o['y']-o[a] for o in q]):+.4f} (se {cse(q,a):.4f}) hit-ask {np.mean([o['y']-float(o['ask']) for o in q if o['ask'] is not None]):+.4f}")
P('(b) all near-tip legs cal>=0.75 by cal_n (calibrator support):')
s2=[r for r in rows if r['p']>=0.75 and isinstance(r['cal_n'],(int,float))]
P('  legs with cal_n',len(s2),'of',len([r for r in rows if r['p']>=0.75]))
if s2:
    qs=np.quantile([r['cal_n'] for r in s2],[1/3,2/3])
    P('  tercile cuts',[round(float(v)) for v in qs])
    for lo,hi,lab in [(-1,qs[0],'low'),(qs[0],qs[1],'mid'),(qs[1],1e12,'high')]:
        q=[dict(r,cal=r['p']) for r in s2 if lo<r['cal_n']<=hi]
        if q: P(f"  {lab:4s} n {len(q)} games {len(set(o['game'] for o in q))} cal_n {min(o['cal_n'] for o in q)}-{max(o['cal_n'] for o in q)} hit-cal {np.mean([o['y']-o['p'] for o in q]):+.4f} (se {cse(q,'cal'):.4f})")
    for s in sorted(set(r['sport'] for r in s2)):
        q=[r for r in s2 if r['sport']==s]
        if len(q)<200: continue
        c=np.median([r['cal_n'] for r in q])
        a=[dict(r,cal=r['p']) for r in q if r['cal_n']<=c]; b=[dict(r,cal=r['p']) for r in q if r['cal_n']>c]
        if a and b: P(f"  {s:6s} median cal_n {c:.0f}: <=med n {len(a)} hit-cal {np.mean([o['y']-o['p'] for o in a]):+.4f} (se {cse(a,'cal'):.4f}) | >med n {len(b)} hit-cal {np.mean([o['y']-o['p'] for o in b]):+.4f} (se {cse(b,'cal'):.4f})")
open('research/web_scout/scout337_region_calib_caln.out.txt','w').write('\n'.join(out)+'\n')
