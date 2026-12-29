# scout272: side-split calibration audit across all tracked Kalshi markets (extends #271 beyond CBB totals).
# Near-tip (<=3h) last snapshot, settled yes/no, cal_p >= 0.75. YES side vs NO side hit minus cal_p and minus mid, cluster se by game.
# read-only, exploratory.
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
last={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker')
    if tk not in res or r.get('cal_p') is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,r)
rows=[]
for (tk,side),(lead,r) in last.items():
    if side not in ('yes','no') or r['cal_p']<0.75: continue
    a,b=r.get('ask'),r.get('bid'); mid=(a+b)/2 if a is not None and b is not None and a>b else None
    rows.append(dict(y=1.0 if res[tk]==side else 0.0,cp=r['cal_p'],mid=mid,side=side,grp=f"{r.get('sport')}/{r.get('market')}",g=r.get('game_id') or r.get('event'),day=r['tip'][:10]))
P('settled near-tip legs cal_p>=0.75:',len(rows),'tip days',min(x['day'] for x in rows),'to',max(x['day'] for x in rows))
def rep(v,lbl):
    if len(v)<50: P(f'  {lbl:10s} n={len(v)} (too few)'); return
    d={}
    for x in v: d.setdefault(x['g'],[]).append(x['y']-x['cp'])
    m=np.mean([x['y']-x['cp'] for x in v]); se=np.sqrt(sum((sum(z)-m*len(z))**2 for z in d.values()))/len(v)
    vm=[x for x in v if x['mid'] is not None]
    days={}
    for x in v: days.setdefault(x['day'],[]).append(x['y']-x['cp'])
    neg=sum(1 for z in days.values() if len(z)>=10 and np.mean(z)<0); tot=sum(1 for z in days.values() if len(z)>=10)
    P(f'  {lbl:10s} n={len(v):5d} games={len(d):4d} hit {100*np.mean([x["y"] for x in v]):5.1f} cal {100*np.mean([x["cp"] for x in v]):5.1f} hit-cal {100*m:+5.1f} (cl se {100*se:.1f}) hit-mid {100*np.mean([x["y"]-x["mid"] for x in vm]) if vm else float("nan"):+5.1f} | days neg {neg}/{tot}')
from collections import Counter
for grp,c in Counter(x['grp'] for x in rows).most_common():
    if c<100: continue
    P(f'== {grp}')
    for s in ('yes','no'): rep([x for x in rows if x['grp']==grp and x['side']==s], s.upper())
open('research/web_scout/scout272_side_calib_audit.out.txt','w').write('\n'.join(out)+'\n')
