# scout239: are stale Kalshi quotes (bid/ask unchanged for hours before tip) mispriced at the >=75% end? read-only, exploratory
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
snaps={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); a,b=r.get('ask'),r.get('bid')
    if tk not in res or a is None or b is None or a<=b or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>8: continue
    k=(tk,r.get('side'))
    snaps.setdefault(k,{'s':[],'meta':(r.get('sport'),r.get('market'),r.get('game_id') or r.get('event'))})['s'].append((lead,a,b))
rows=[]
for k,v in snaps.items():
    s=sorted(v['s'],reverse=True)  # earliest first
    late=[x for x in s if x[0]<=3]
    if not late or len(s)<3 or s[0][0]-late[-1][0]<3: continue
    last=late[-1]; mid=(last[1]+last[2])/2
    if mid<0.75: continue
    pairs=set((x[1],x[2]) for x in s)
    nchg=sum(1 for x,y in zip(s,s[1:]) if (x[1],x[2])!=(y[1],y[2]))
    y=1 if res[k[0]][0]==k[1] else 0
    rows.append(dict(mid=mid,a=last[1],b=last[2],sp=round(100*(last[1]-last[2])),y=y,chg=nchg,rate=nchg/(len(s)-1),n=len(s),sport=v['meta'][0],g=v['meta'][2],day=res[k[0]][1][:10]))
P('legs with >=3 snaps spanning >=3h inside 8h, last snap <=3h, mid>=0.75:',len(rows),'days',len(set(r['day'] for r in rows)))
P('snap count median',int(np.median([r['n'] for r in rows])),'changes: zero',sum(r['chg']==0 for r in rows),'1-2',sum(1<=r['chg']<=2 for r in rows),'3+',sum(r['chg']>=3 for r in rows))
def rep(v,label):
    if len(v)<40: P(f'  {label:34s} n={len(v)} (too few)'); return
    y=np.array([r['y'] for r in v],float); m=np.array([r['mid'] for r in v]); a=np.array([r['a'] for r in v]); b=np.array([r['b'] for r in v])
    d={}
    for r,mm in zip(v,m): d.setdefault(r['g'],[]).append(r['y']-mm)
    se=np.sqrt(sum(sum(z)**2 for z in d.values()))/len(v)
    P(f'  {label:34s} n={len(v):5d} games={len(d):4d} hit {100*y.mean():5.1f} mid {100*m.mean():5.1f} ask {100*a.mean():5.1f} | hit-mid {100*(y.mean()-m.mean()):+5.1f} (cl se {100*se:.1f}) hit-ask {100*(y.mean()-a.mean()):+5.1f}')
for lab,f in [('stale (0 changes)',lambda r:r['chg']==0),('some (1-2)',lambda r:1<=r['chg']<=2),('active (3+)',lambda r:r['chg']>=3)]:
    rep([r for r in rows if f(r)],lab)
    rep([r for r in rows if f(r) and r['sp']<=2],lab+' tight')
    rep([r for r in rows if f(r) and r['sp']>=3],lab+' wide')
P('by sport:')
for s in sorted(set(r['sport'] for r in rows),key=str):
    rep([r for r in rows if r['sport']==s and r['chg']==0],f'{s} stale'); rep([r for r in rows if r['sport']==s and r['chg']>=3],f'{s} active')
P('stale by mid band:')
for lo,hi in [(0.75,0.85),(0.85,0.93),(0.93,1.0)]:
    rep([r for r in rows if r['chg']==0 and lo<=r['mid']<hi],f'stale mid[{lo},{hi})'); rep([r for r in rows if r['chg']>=3 and lo<=r['mid']<hi],f'active mid[{lo},{hi})')
days=sorted(set(r['day'] for r in rows)); h=len(days)//2
for lab,f in [('stale',lambda r:r['chg']==0),('active',lambda r:r['chg']>=3)]:
    rep([r for r in rows if f(r) and r['day']<days[h]],lab+' first half'); rep([r for r in rows if f(r) and r['day']>=days[h]],lab+' second half')
open('research/web_scout/scout239_stale_quotes.out.txt','w').write('\n'.join(out)+'\n')
