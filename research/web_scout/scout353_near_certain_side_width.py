# scout353: follow-up to #351. Near-tip (<=3h) settled Kalshi legs at ask>=0.90: is the high-price cost a YES/NO-side effect or a quote-width effect? Read-only, exploratory.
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
    if k not in L or lead<L[k]['lead']:
        fee=r.get('fee'); fee=fee if fee is not None else 0.07*a*(1-a)
        L[k]=dict(lead=lead,a=a,b=b,y=1 if res[tk]==r.get('side') else 0,sp=r.get('sport'),mk=r.get('market'),side=r.get('side'),g=r.get('game_id') or r.get('event'),td=datetime.fromtimestamp(T(r['tip']),PT).strftime('%Y-%m-%d'),fee=fee)
rows=[v for v in L.values() if 0.90<=v['a']<1.0]
dates=sorted(set(v['td'] for v in rows)); md=dates[len(dates)//2]
P('near-tip legs ask>=0.90:',len(rows),dates[0],'-',dates[-1],'half split',md)
def st(v,lab):
    if len(v)<25: P(f'  {lab:34s} n={len(v)} (few)'); return
    y=np.array([x['y'] for x in v]); a=np.array([x['a'] for x in v]); m=np.array([(x['a']+x['b'])/2 for x in v]); f=np.array([x['fee'] for x in v]); w=np.array([x['a']-x['b'] for x in v])
    gs={}
    for x in v: gs[x['g']]=gs.get(x['g'],0)+(x['y']-x['a']-x['fee'])
    se=np.sqrt(sum(z*z for z in gs.values()))/len(v)
    gm={}
    for x in v: gm[x['g']]=gm.get(x['g'],0)+(x['y']-(x['a']+x['b'])/2)
    sem=np.sqrt(sum(z*z for z in gm.values()))/len(v)
    h=[[x['y']-x['a']-x['fee'] for x in v if (x['td']<md)==t] for t in (True,False)]
    P(f'  {lab:34s} n={len(v):5d} g={len(gs):4d} ask {100*a.mean():5.1f} width {100*w.mean():.1f}c hit-mid {100*(y-m).mean():+5.2f} (se {100*sem:.2f}) hit-ask-fee {100*(y-a-f).mean():+5.2f}c (se {100*se:.2f}) H1 {100*np.mean(h[0]) if h[0] else float("nan"):+.2f} H2 {100*np.mean(h[1]) if h[1] else float("nan"):+.2f}')
for lo,hi in [(0.90,0.95),(0.95,1.0)]:
    P(f'== ask {lo:.2f}-{hi:.2f}')
    B=[x for x in rows if lo<=x['a']<hi]
    for s in ('yes','no'): st([x for x in B if x['side']==s],f'side {s}')
    st([x for x in B if x['a']-x['b']<=0.011],'width 1c')
    st([x for x in B if 0.011<x['a']-x['b']<=0.021],'width 2c')
    st([x for x in B if x['a']-x['b']>0.021],'width 3c+')
    for sp in ('nba','ncaab'):
        for s in ('yes','no'): st([x for x in B if x['side']==s and x['sp']==sp],f'{sp} side {s}')
open('research/web_scout/scout353_near_certain_side_width.out.txt','w').write('\n'.join(out)+'\n')

P('== excluding CBB totals (#241 overlap), by side and band')
for lo,hi in [(0.90,0.95),(0.95,1.0)]:
    B=[x for x in rows if lo<=x['a']<hi and not (x['sp']=='ncaab' and x['mk']=='total')]
    for s in ('yes','no'): st([x for x in B if x['side']==s],f'{lo:.2f}-{hi:.2f} side {s} (no CBB tot)')
    for mk in sorted(set((x['sp'],x['mk']) for x in B),key=str):
        for s in ('yes','no'): st([x for x in B if (x['sp'],x['mk'])==mk and x['side']==s],f'{mk[0]}/{mk[1]} {s}')
open('research/web_scout/scout353_near_certain_side_width.out.txt','w').write('\n'.join(out)+'\n')

