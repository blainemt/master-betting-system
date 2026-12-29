# scout234: Kalshi price reliability at the >=80% end (favorite-longshot check) on settled forward-tracker legs; read-only, exploratory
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
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=(r['result'],r.get('settled',''))
last={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); a,b=r.get('ask'),r.get('bid')
    if tk not in res or a is None or b is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>6: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,a,b,r.get('sport'),r.get('market'),1 if res[tk][0]==r.get('side') else 0,res[tk][1][:10])
rows=list(last.values()); P('last-logged-within-6h legs',len(rows),'settle dates',sorted(set(x[6] for x in rows))[:1],sorted(set(x[6] for x in rows))[-1:])
bins=[0.80,0.85,0.90,0.93,0.96,0.99]
def rep(sel,label):
    v=[x for x in rows if sel(x)]
    for lo,hi in zip(bins[:-1],bins[1:]):
        w=[x for x in v if lo<=x[1]<hi]
        if len(w)<40: continue
        y=np.array([x[5] for x in w]); a=np.array([x[1] for x in w]); m=np.array([(x[1]+x[2])/2 for x in w])
        se=np.sqrt(y.mean()*(1-y.mean())/len(w))
        P(f'  {label:22s} ask [{lo:.2f},{hi:.2f}) n={len(w):5d} hit {y.mean()*100:5.1f}% (se {se*100:.1f}) mean ask {a.mean()*100:5.1f}% mean mid {m.mean()*100:5.1f}% -> hit-ask {100*(y.mean()-a.mean()):+.1f} pp; games-days {len(set(x[6] for x in w))}')
rep(lambda x:True,'ALL')
for sm in sorted(set((x[3],x[4]) for x in rows),key=str):
    rep(lambda x,sm=sm:(x[3],x[4])==sm,f'{sm[0]}/{sm[1]}')
open('research/web_scout/scout234_kalshi_fav_reliability.out.txt','w').write('\n'.join(out)+'\n')
