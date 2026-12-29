# scout268: Kalshi "attention" proxy (after Polymarket attention-vs-information, arXiv 2610.37669): does the number of ladder rungs
# listed for an event (how many tickers our tracker saw per event) relate to near-tip mispricing of >=75% legs? read-only, exploratory.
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
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=r['result']
ev_tk={}; last={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); ev=r.get('event')
    if not tk or not ev: continue
    ev_tk.setdefault(ev,set()).add(tk)
    if tk not in res: continue
    a,b=r.get('ask'),r.get('bid')
    if a is None or b is None or a<=b or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,a,b,r.get('sport'),r.get('market'),r.get('game_id') or ev,ev,r.get('cal_p'))
rows=[]
for (tk,side),(lead,a,b,sp,mk,g,ev,cp) in last.items():
    mid=(a+b)/2
    if mid<0.75 or side not in ('yes','no'): continue
    rows.append(dict(y=1.0 if res[tk]==side else 0.0,mid=mid,a=a,grp=f'{sp}/{mk}',g=g,nr=len(ev_tk[ev]),side=side,cp=cp))
P('settled near-tip (<=3h) legs with mid>=0.75:',len(rows))
def rep(v,lbl):
    if len(v)<60: P(f'    {lbl:28s} n={len(v)} (too few)'); return
    d={}
    for r in v: d.setdefault(r['g'],[]).append(r['y']-r['mid'])
    m=np.mean([r['y']-r['mid'] for r in v]); gm=[np.sum(x) for x in d.values()]
    se=np.sqrt(np.sum((np.array(gm)-m*np.array([len(x) for x in d.values()]))**2))/len(v)
    ha=np.mean([r['y']-r['a'] for r in v])
    P(f'    {lbl:28s} n={len(v):5d} games={len(d):4d} rungs med {int(np.median([r["nr"] for r in v])):3d} hit {100*np.mean([r["y"] for r in v]):5.1f} mid {100*np.mean([r["mid"] for r in v]):5.1f} hit-mid {100*m:+5.1f} (cl se {100*se:.1f}) hit-ask {100*ha:+5.1f}')
from collections import Counter
for grp,c in Counter(r['grp'] for r in rows).most_common():
    v=[r for r in rows if r['grp']==grp]
    if len(v)<180: continue
    q=np.quantile([r['nr'] for r in v],[1/3,2/3])
    P(f'== {grp} n={len(v)} rung terciles cut {q[0]:.0f}/{q[1]:.0f}')
    rep([r for r in v if r['nr']<=q[0]],'few rungs')
    rep([r for r in v if q[0]<r['nr']<=q[1]],'mid rungs')
    rep([r for r in v if r['nr']>q[1]],'many rungs')
P('== pooled, within-group tercile rank')
pool={0:[],1:[],2:[]}
for grp in set(r['grp'] for r in rows):
    v=[r for r in rows if r['grp']==grp]
    if len(v)<180: continue
    q=np.quantile([r['nr'] for r in v],[1/3,2/3])
    for r in v: pool[0 if r['nr']<=q[0] else (1 if r['nr']<=q[1] else 2)].append(r)
for k,l in zip(range(3),['few','mid','many']): rep(pool[k],l+' (pooled)')
open('research/web_scout/scout268_kalshi_rung_attention.out.txt','w').write('\n'.join(out)+'\n')
