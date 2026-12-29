# scout351 diagnostic: near-tip (<=3h) settled Kalshi legs with late mid in [0.80,0.99): hit minus mid by sport/market/side, game-clustered se, split by tip-date halves. Read-only, exploratory.
import json, numpy as np
from datetime import datetime, timezone, timedelta
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
PT=timezone(timedelta(hours=-8))
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=r['result']
L={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); a,b=r.get('ask'),r.get('bid')
    if tk not in res or a is None or b is None or not b or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3 or a-b>0.06: continue
    k=(tk,r.get('side'))
    if k not in L or lead<L[k][0]:
        L[k]=(lead,(a+b)/2,1 if res[tk]==r.get('side') else 0,r.get('sport'),r.get('market'),r.get('side'),r.get('game_id') or r.get('event'),datetime.fromtimestamp(T(r['tip']),PT).strftime('%Y-%m-%d'),r.get('threshold'))
rows=[v for v in L.values() if 0.80<=v[1]<0.99]
dates=sorted(set(v[7] for v in rows)); mid_d=dates[len(dates)//2]
P('legs',len(rows),'dates',dates[0],'-',dates[-1],'split at',mid_d)
def st(v):
    if len(v)<30: return None
    gs={}
    for x in v: gs[x[6]]=gs.get(x[6],0)+(x[2]-x[1])
    r=np.mean([x[2]-x[1] for x in v]); se=np.sqrt(sum(z*z for z in gs.values()))/len(v)
    return len(v),len(gs),100*r,100*se
for key in sorted(set((v[3],v[4],v[5]) for v in rows),key=str):
    v=[x for x in rows if (x[3],x[4],x[5])==key]
    a=st(v); h1=st([x for x in v if x[7]<mid_d]); h2=st([x for x in v if x[7]>=mid_d])
    if a: P(f'{key[0]:6s} {key[1]:16s} {key[2]:3s} n={a[0]:5d} g={a[1]:4d} hit-mid {a[2]:+5.1f} (se {a[3]:.1f}) | H1 {h1[2] if h1 else float("nan"):+5.1f} H2 {h2[2] if h2 else float("nan"):+5.1f}')
open('research/web_scout/scout351_side_market_grid.out.txt','w').write('\n'.join(out)+'\n')
