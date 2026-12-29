# scout236: does early->late Kalshi price drift predict outcome beyond the near-tip price (steam vs overreaction)? settled forward-tracker legs; read-only, exploratory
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
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=(r['result'],r.get('settled','')[:10])
E={};L={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); a,b=r.get('ask'),r.get('bid')
    if tk not in res or a is None or b is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0: continue
    k=(tk,r.get('side')); rec=(lead,a,b,r.get('sport'),r.get('market'),1 if res[tk][0]==r.get('side') else 0,res[tk][1],r.get('fee'),r.get('game_id') or r.get('event'))
    if lead>=8 and (k not in E or lead>E[k][0]): E[k]=rec
    if lead<=3 and (k not in L or lead<L[k][0]): L[k]=rec
rows=[]
for k in E:
    if k in L and E[k][2]>0 and L[k][2]>0 and (E[k][1]-E[k][2])<=0.06 and (L[k][1]-L[k][2])<=0.06:
        e,l=E[k],L[k]; rows.append(((l[1]+l[2])/2-(e[1]+e[2])/2,l[1],(l[1]+l[2])/2,l[5],l[3],l[4],l[8],l[6],l[7]))
P('legs with early (>=8h) and late (<=3h) quotes, both books <=6c wide:',len(rows))
def rep(v,label):
    if len(v)<40: return
    d=np.array([x[0] for x in v]); a=np.array([x[1] for x in v]); m=np.array([x[2] for x in v]); y=np.array([x[3] for x in v]); fee=np.array([x[8] if x[8] is not None else 0.07*x[1]*(1-x[1]) for x in v])
    pnl=y-a-fee
    P(f'  {label:36s} n={len(v):5d} games {len(set(x[6] for x in v)):4d} drift {d.mean()*100:+5.1f}c hit {y.mean()*100:5.1f}% late mid {m.mean()*100:5.1f}% (hit-mid {100*(y.mean()-m.mean()):+.1f} pp, se {100*np.sqrt(y.mean()*(1-y.mean())/len(v)):.1f}) late-ask pnl {pnl.mean()*100:+.2f}c')
for lo in [0.0,0.70,0.80]:
    P(f'== late ask >= {lo:.2f}')
    for lab,f in [('drift <= -4c (faded)',lambda x:x[0]<=-0.04),('-4c < drift < +4c',lambda x:-0.04<x[0]<0.04),('drift >= +4c (steamed)',lambda x:x[0]>=0.04),('drift >= +8c',lambda x:x[0]>=0.08)]:
        rep([x for x in rows if f(x) and lo<=x[1]<0.99],lab)
P('-- by sport/market, late ask 0.50-0.99, steamed (>=+4c) vs faded (<=-4c)')
for sm in sorted(set((x[4],x[5]) for x in rows),key=str):
    rep([x for x in rows if (x[4],x[5])==sm and x[0]>=0.04 and 0.5<=x[1]<0.99],f'{sm[0]}/{sm[1]} steamed')
    rep([x for x in rows if (x[4],x[5])==sm and x[0]<=-0.04 and 0.5<=x[1]<0.99],f'{sm[0]}/{sm[1]} faded')
open('research/web_scout/scout236_drift_vs_outcome.out.txt','w').write('\n'.join(out)+'\n')
