# scout360: nested floor arms are highly correlated -> case for covariance-aware multivariate e-process (Arnold, Masini, Ziegel arXiv 2612.14533). Read-only, exploratory. Loader copied from scout354.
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
    if x.get('ask') is None or x.get('bid') is None: continue
    a=float(x['ask']); b=float(x['bid'])
    if not (0<a<1) or a-b>0.06: continue
    rows.append(dict(sport=x['sport'],date=x['tip'][:10],tip=x['tip'],game=x.get('game_id') or x.get('event'),p=float(x['cal_p']),y=1 if res[x['ticker']]==x['side'] else 0,ask=a,mid=(a+b)/2))
P('near-tip settled legs with <=6c book',len(rows),'dates',min(r['date'] for r in rows),max(r['date'] for r in rows))
floors=[0.70,0.75,0.80,0.85]
days=sorted(set(r['date'] for r in rows))
for key in ['ask','mid']:
    P('\n== metric d = y -',key,'(per-leg), arms = cal_p >= floor (nested, like the grid) ==')
    M=[]
    for f in floors:
        sel=[r for r in rows if r['p']>=f]
        g={}
        for r in sel: g.setdefault(r['game'],[]).append(r['y']-r[key])
        gv=np.array([sum(v) for v in g.values()]); se=math.sqrt(len(gv)*np.var(gv))/len(sel)
        dm=[np.mean([r['y']-r[key] for r in sel if r['date']==d]) if any(r['date']==d for r in sel) else np.nan for d in days]
        M.append(dm)
        P(f'floor {f:.2f}: n={len(sel)} games={len(g)} mean={100*np.mean([r["y"]-r[key] for r in sel]):+.2f}pp cl_se={100*se:.2f}')
    M=np.array(M); ok=~np.isnan(M).any(axis=0); C=np.corrcoef(M[:,ok])
    P('daily-mean correlation across',int(ok.sum()),'days:')
    for i,f in enumerate(floors): P(f'  {f:.2f}', ' '.join(f'{C[i,j]:+.2f}' for j in range(len(floors))))
    # disjoint bands for contrast
    B=[(0.70,0.75),(0.75,0.80),(0.80,0.85),(0.85,1.01)]
    D=np.array([[np.mean([r['y']-r[key] for r in rows if lo<=r['p']<hi and r['date']==d]) if any(lo<=r['p']<hi and r['date']==d for r in rows) else np.nan for d in days] for lo,hi in B])
    ok2=~np.isnan(D).any(axis=0); C2=np.corrcoef(D[:,ok2])
    P('disjoint bands daily corr (0.70-0.75,0.75-0.80,0.80-0.85,0.85+), days',int(ok2.sum()),':')
    for i in range(4): P('  ',' '.join(f'{C2[i,j]:+.2f}' for j in range(4)))
open('research/web_scout/scout360_nested_arm_corr.out.txt','w').write('\n'.join(out)+'\n')
