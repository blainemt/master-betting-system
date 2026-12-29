# scout255: do near-tip Kalshi asks at round prices (x.x0 / x.x5) differ from non-round asks in hit-ask? read-only, exploratory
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
    if tk not in res or a is None or b is None or a<=b or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k]['lead']:
        last[k]=dict(lead=lead,a=a,b=b,y=1 if res[tk][0]==r.get('side') else 0,day=res[tk][1][:10],sport=r.get('sport'),game=tk.split('-')[1] if '-' in tk else tk)
rows=[x for x in last.values() if 0.70<=x['a']<=0.97]
P('near-tip legs with ask 0.70-0.97:',len(rows))
def show(lbl,sel):
    if len(sel)<30: P(f'  {lbl:34s} n={len(sel)} (too few)'); return
    y=np.array([x['y'] for x in sel],float); a=np.array([x['a'] for x in sel]); m=np.array([(x['a']+x['b'])/2 for x in sel]); g=np.array([x['game'] for x in sel])
    r=y-a; se=np.sqrt(sum(r[g==v].sum()**2 for v in np.unique(g)))/len(r)
    P(f'  {lbl:34s} n={len(sel):5d} games={len(np.unique(g)):3d} hit {100*y.mean():5.1f} ask {100*a.mean():5.1f} mid {100*m.mean():5.1f} hit-ask {100*r.mean():+5.1f} (cl se {100*se:.1f})')
cent=lambda x:int(round(x['a']*100))
for half,cond in (('all',lambda x:True),('settle<=Dec6',lambda x:x['day']<='2026-12-06'),('settle>Dec6',lambda x:x['day']>'2026-12-06')):
    P(half)
    S=[x for x in rows if cond(x)]
    show('round ask (cent%5==0)',[x for x in S if cent(x)%5==0])
    show('ask one cent below round (4,9)',[x for x in S if cent(x)%5==4])
    show('ask one cent above round (1,6)',[x for x in S if cent(x)%5==1])
    show('other (2,3,7,8)',[x for x in S if cent(x)%5 in (2,3)])
for s in ('ncaab','nba','nhl'):
    S=[x for x in rows if x['sport']==s]; P(s)
    show('round',[x for x in S if cent(x)%5==0]); show('non-round',[x for x in S if cent(x)%5!=0])
open('research/web_scout/scout255_round_ask.out.txt','w').write('\n'.join(out)+'\n')
