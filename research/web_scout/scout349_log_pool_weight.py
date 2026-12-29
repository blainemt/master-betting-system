# scout349: log opinion pool weight on cal_p vs Kalshi mid (Pitcan arXiv 2608.11505). Read-only, exploratory. Loader copied from scout337.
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

# scout349: logarithmic opinion pool weight on cal_p vs the Kalshi mid (after Pitcan, arXiv 2608.11505), near-tip legs, walk-forward per sport.
for r in rows:
    r['mid']=min(max((float(r['ask'])+float(r['bid']))/2,0.005),0.995) if r['ask'] is not None and r['bid'] is not None else None
rows=[r for r in rows if r['mid'] is not None]
P('legs with mid',len(rows))
W=np.round(np.arange(-0.5,1.51,0.05),2)
def pool(r,w): return 1/(1+math.exp(-(w*lg(r['p'])+(1-w)*lg(r['mid']))))
def bestw(tr):
    return float(W[np.argmin([np.mean([ll(pool(r,w),r['y']) for r in tr]) for w in W])])
P('(a) in-sample best w by sport (all legs / legs with max(cal,mid)>=0.75)')
for sp in sorted(set(r['sport'] for r in rows)):
    q=[r for r in rows if r['sport']==sp]; h=[r for r in q if max(r['p'],r['mid'])>=0.75]
    P(f"  {sp:6s} n {len(q)} w_all {bestw(q):+.2f} | n_hi {len(h)} w_hi {bestw(h) if len(h)>=100 else float('nan'):+.2f}")
dates=sorted(set(r['date'] for r in rows)); recs=[]
for d in dates[5:]:
    te=[r for r in rows if r['date']==d]; ws={}
    for sp in set(r['sport'] for r in te):
        tr=[r for r in rows if r['date']<d and r['sport']==sp and max(r['p'],r['mid'])>=0.70]
        ws[sp]=bestw(tr) if len(tr)>=150 else None
    for r in te:
        w=ws.get(r['sport']); o=dict(r); o['pool']=pool(r,w) if w is not None else r['mid']; o['w']=w; recs.append(o)
P('(b) walk-forward (expanding, per sport, fit on legs with max(cal,mid)>=0.70)', len(recs))
sel=[o for o in recs if max(o['p'],o['mid'])>=0.75 and o['w'] is not None]
for k in ('p','mid','pool'):
    P(f"  hi-band n {len(sel)} {k:4s} ll {np.mean([ll(o[k],o['y']) for o in sel]):.4f} hit-p {np.mean([o['y']-o[k] for o in sel]):+.4f} (se {cse(sel,k):.4f})")
for sp in sorted(set(o['sport'] for o in sel)):
    q=[o for o in sel if o['sport']==sp]; wl=[o['w'] for o in q]
    P(f"  {sp:6s} n {len(q)} w median {np.median(wl):+.2f} (range {min(wl):+.2f}..{max(wl):+.2f}) ll cal {np.mean([ll(o['p'],o['y']) for o in q]):.4f} mid {np.mean([ll(o['mid'],o['y']) for o in q]):.4f} pool {np.mean([ll(o['pool'],o['y']) for o in q]):.4f}")
for k in ('p','mid','pool'):
    q=[o for o in recs if o['w'] is not None and o[k]>=0.80]
    P(f"  own>=0.80 by {k:4s} n {len(q)} hit {np.mean([o['y'] for o in q]):.3f} hit-p {np.mean([o['y']-o[k] for o in q]):+.4f} (se {cse(q,k):.4f}) hit-ask {np.mean([o['y']-float(o['ask']) for o in q]):+.4f}")
open('research/web_scout/scout349_log_pool_weight.out.txt','w').write('\n'.join(out)+'\n')
