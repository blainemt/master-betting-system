# scout238: does near-tip Kalshi spread width change where the truth sits inside the spread for >=75% legs? read-only, exploratory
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
    if tk not in res or a is None or b is None or not r.get('tip') or not r.get('logged_at'): continue
    if a<=b: continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]:
        last[k]=(lead,a,b,r.get('sport'),r.get('market'),1 if res[tk][0]==r.get('side') else 0,res[tk][1][:10],r.get('game_id') or r.get('event'))
rows=[x for x in last.values() if (x[1]+x[2])/2>=0.75]
P('near-tip (<=3h) last-logged legs with mid>=0.75:',len(rows),'settle days',len(set(x[6] for x in rows)))
def rep(v,label):
    if len(v)<40: P(f'  {label:30s} n={len(v)} (too few)'); return
    y=np.array([x[5] for x in v],float); a=np.array([x[1] for x in v]); b=np.array([x[2] for x in v]); m=(a+b)/2
    g=collections_games=len(set(x[7] for x in v))
    # game-clustered se of hit-mid
    d={}
    for x,yy,mm in zip(v,y,m): d.setdefault(x[7],[]).append(yy-mm)
    sums=np.array([sum(z) for z in d.values()]); se=np.sqrt((sums**2).sum())/len(v)
    pos=(y.mean()-b.mean())/max(1e-9,(a-b).mean())
    P(f'  {label:30s} n={len(v):5d} games={g:4d} hit {100*y.mean():5.1f} bid {100*b.mean():5.1f} mid {100*m.mean():5.1f} ask {100*a.mean():5.1f} | hit-mid {100*(y.mean()-m.mean()):+5.1f} (cl se {100*se:.1f}) hit-ask {100*(y.mean()-a.mean()):+5.1f} | truth position in spread {pos:+.2f} (0=bid,1=ask)')
sp=lambda x: round(100*(x[1]-x[2]))
for lo,hi,lab in [(1,1,'spread 1c'),(2,2,'spread 2c'),(3,4,'spread 3-4c'),(5,99,'spread >=5c')]:
    rep([x for x in rows if lo<=sp(x)<=hi],lab)
P('by mid band x spread (1-2c vs >=3c):')
for lo,hi in [(0.75,0.85),(0.85,0.93),(0.93,1.0)]:
    for s_lo,s_hi,lab in [(1,2,'tight'),(3,99,'wide')]:
        rep([x for x in rows if lo<=(x[1]+x[2])/2<hi and s_lo<=sp(x)<=s_hi],f'mid[{lo:.2f},{hi:.2f}) {lab}')
P('by sport, wide (>=3c) only:')
for s in sorted(set(x[3] for x in rows),key=str):
    rep([x for x in rows if x[3]==s and sp(x)>=3],f'{s} wide')
    rep([x for x in rows if x[3]==s and sp(x)<=2],f'{s} tight')
days=sorted(set(x[6] for x in rows))
h=len(days)//2
P('split-half stability (wide >=3c): first days',days[0],'-',days[h-1],'| second',days[h],'-',days[-1])
rep([x for x in rows if sp(x)>=3 and x[6]<days[h]],'wide first half')
rep([x for x in rows if sp(x)>=3 and x[6]>=days[h]],'wide second half')
open('research/web_scout/scout238_spread_width_near_tip.out.txt','w').write('\n'.join(out)+'\n')
