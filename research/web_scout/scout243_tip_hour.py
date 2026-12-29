# scout243: near-tip Kalshi calibration (>=0.75) by tip time (ET): are late-night tips (thin, West Coast) mispriced? read-only, exploratory
import json, numpy as np
from datetime import datetime, timezone, timedelta
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00'))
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
    tip=T(r['tip']); lead=(tip-T(r['logged_at'])).total_seconds()/3600
    if lead<=0 or lead>3: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]:
        et=tip.astimezone(timezone(timedelta(hours=-5)))
        last[k]=(lead,a,b,r.get('sport'),r.get('market'),1 if res[tk][0]==r.get('side') else 0,res[tk][1][:10],r.get('game_id') or r.get('event'),et.hour+et.minute/60,et.weekday())
rows=[x for x in last.values() if (x[1]+x[2])/2>=0.75]
P('near-tip legs mid>=0.75:',len(rows))
def rep(v,label):
    if len(v)<40: P(f'  {label:30s} n={len(v)} (too few)'); return
    y=np.array([x[5] for x in v],float); a=np.array([x[1] for x in v]); m=np.array([(x[1]+x[2])/2 for x in v]); sp=np.array([x[1]-x[2] for x in v])
    d={}
    for x,mm in zip(v,m): d.setdefault(x[7],[]).append(x[5]-mm)
    se=np.sqrt(sum(sum(z)**2 for z in d.values()))/len(v)
    P(f'  {label:30s} n={len(v):5d} games={len(d):4d} hit {100*y.mean():5.1f} mid {100*m.mean():5.1f} spread {100*sp.mean():.1f}c | hit-mid {100*(y.mean()-m.mean()):+5.1f} (cl se {100*se:.1f}) hit-ask {100*(y.mean()-a.mean()):+5.1f}')
buckets=[(0,19,'tip before 7pm ET'),(19,21,'7-9pm ET'),(21,22.5,'9-10:30pm ET'),(22.5,30,'10:30pm+ ET')]
for lo,hi,lab in buckets:
    rep([x for x in rows if lo<=x[8]<hi],lab)
    for s in ('ncaab','nba','nhl'): rep([x for x in rows if lo<=x[8]<hi and x[3]==s],'   '+s)
P('weekend (Sat/Sun) vs weekday:')
rep([x for x in rows if x[9]>=5],'weekend'); rep([x for x in rows if x[9]<5],'weekday')
open('research/web_scout/scout243_tip_hour.out.txt','w').write('\n'.join(out)+'\n')
