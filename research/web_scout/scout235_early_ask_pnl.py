# scout235: does buying at the EARLY ask pay when cal_p exceeds it? (wide/early books, #232-234 follow-up); settled forward-tracker legs; read-only, exploratory
import json, numpy as np, collections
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
first={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); a,b,p=r.get('ask'),r.get('bid'),r.get('cal_p')
    if tk not in res or a is None or b is None or p is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<18: continue
    k=(tk,r.get('side'))
    if k not in first or lead>first[k][0]: first[k]=(lead,a,b,p,r.get('sport'),r.get('market'),1 if res[tk][0]==r.get('side') else 0,res[tk][1],r.get('fee'),r.get('game_id') or r.get('event'))
rows=list(first.values()); P('earliest >=18h quote per settled ticker-side:',len(rows))
def rep(v,label):
    if len(v)<30: return
    y=np.array([x[6] for x in v]); a=np.array([x[1] for x in v]); fee=np.array([x[8] if x[8] is not None else 0.07*x[1]*(1-x[1]) for x in v])
    pnl=y-a-fee  # per $1-payout contract
    se=pnl.std()/np.sqrt(len(v)); ng=len(set(x[9] for x in v)); nd=len(set(x[7] for x in v))
    P(f'  {label:44s} n={len(v):5d} games {ng:4d} days {nd} hit {y.mean()*100:5.1f}% ask {a.mean()*100:5.1f}% cal {np.mean([x[3] for x in v])*100:5.1f}% pnl/contract {pnl.mean()*100:+.2f}c (se {se*100:.2f}, naive) ROI {pnl.sum()/(a+fee).sum()*100:+.1f}%')
for wlab,wf in [('wide>=4c',lambda x:x[1]-x[2]>=0.035),('any width',lambda x:True)]:
    for th in [0.0,0.03,0.06,0.10]:
        for lo in [0.0,0.80]:
            v=[x for x in rows if wf(x) and x[3]-x[1]>=th and x[1]>=lo and x[1]<0.99]
            rep(v,f'{wlab} edge>={th:.2f} ask>={lo:.2f}')
P('-- by sport/market, wide>=4c, edge>=0.03, ask>=0.50')
for sm in sorted(set((x[4],x[5]) for x in rows),key=str):
    rep([x for x in rows if (x[4],x[5])==sm and x[1]-x[2]>=0.035 and x[3]-x[1]>=0.03 and 0.5<=x[1]<0.99],f'{sm[0]}/{sm[1]}')
P('-- by settle day, wide>=4c, edge>=0.03, ask>=0.80')
for d in sorted(set(x[7] for x in rows)):
    rep([x for x in rows if x[7]==d and x[1]-x[2]>=0.035 and x[3]-x[1]>=0.03 and 0.8<=x[1]<0.99],d)
open('research/web_scout/scout235_early_ask_pnl.out.txt','w').write('\n'.join(out)+'\n')
