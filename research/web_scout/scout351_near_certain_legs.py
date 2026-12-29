# scout351: near-certain Kalshi legs (after Saguillo, Giacomelli & Kiffer arXiv 2612.13723 'Risk Arbitrage' false positives). Near-tip (<=3h) settled forward-tracker legs, book <=6c wide, by late ask band: hit vs ask and vs ask+fee, game-clustered se, by sport and date half. Read-only, exploratory.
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
        fee=r.get('fee'); fee=fee if fee is not None else 0.07*a*(1-a)
        L[k]=(lead,a,b,1 if res[tk]==r.get('side') else 0,r.get('sport'),r.get('market'),r.get('game_id') or r.get('event'),datetime.fromtimestamp(T(r['tip']),PT).strftime('%Y-%m-%d'),fee,r.get('cal_p'))
rows=list(L.values()); dates=sorted(set(v[7] for v in rows)); md=dates[len(dates)//2]
P('near-tip legs',len(rows),dates[0],'-',dates[-1],'half split',md)
def st(v,lab):
    if len(v)<25: P(f'  {lab:28s} n={len(v)} (few)'); return
    y=np.array([x[3] for x in v]); a=np.array([x[1] for x in v]); m=np.array([(x[1]+x[2])/2 for x in v]); f=np.array([x[8] for x in v])
    gs={}
    for x in v: gs[x[6]]=gs.get(x[6],0)+(x[3]-x[1]-x[8])
    se=np.sqrt(sum(z*z for z in gs.values()))/len(v)
    h1=[x[3]-x[1]-x[8] for x in v if x[7]<md]; h2=[x[3]-x[1]-x[8] for x in v if x[7]>=md]
    P(f'  {lab:28s} n={len(v):5d} g={len(gs):4d} hit {100*y.mean():5.1f} ask {100*a.mean():5.1f} mid {100*m.mean():5.1f} fee {100*f.mean():.2f}c  hit-ask-fee {100*(y-a-f).mean():+5.2f}c (cl se {100*se:.2f}) | H1 {100*np.mean(h1) if h1 else float("nan"):+.2f} H2 {100*np.mean(h2) if h2 else float("nan"):+.2f}  misses {int((1-y).sum())}')
bands=[(0.80,0.90),(0.90,0.95),(0.95,0.98),(0.98,1.00)]
P('== all sports, by late ask band')
for lo,hi in bands: st([x for x in rows if lo<=x[1]<hi],f'ask {lo:.2f}-{hi:.2f}')
for sp in sorted(set(x[4] for x in rows)):
    P('==',sp)
    for lo,hi in bands: st([x for x in rows if x[4]==sp and lo<=x[1]<hi],f'{sp} ask {lo:.2f}-{hi:.2f}')
P('== ask>=0.95 by market')
for mk in sorted(set((x[4],x[5]) for x in rows),key=str): st([x for x in rows if (x[4],x[5])==mk and x[1]>=0.95],f'{mk[0]}/{mk[1]}')
P('== parlay view: cost per leg in log-multiplier terms, mean log(hit-rate/ask) by band (fee ignored; Kalshi combos priced off asks)')
for lo,hi in bands:
    v=[x for x in rows if lo<=x[1]<hi]
    if v: y=np.mean([x[3] for x in v]); a=np.mean([x[1] for x in v]); P(f'  ask {lo:.2f}-{hi:.2f}: log(hit/ask) {np.log(y/a):+.4f} per leg')
open('research/web_scout/scout351_near_certain_legs.out.txt','w').write('\n'.join(out)+'\n')
