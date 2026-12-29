# scout id 287: fit-free check of #285's rule. On settled tracker legs with cal_p>=0.80 (last snapshot <=3h), compare log loss / Brier / calibration of cal_p, mid, ask, min(cal_p,ask), min(cal_p,mid), by date half and market. read-only, exploratory.
import json, math
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('status') in ('finalized','settled') and x.get('result') in ('yes','no'): res[x['ticker']]=x['result']
last={}
for l in open('research/forward_tracker/log.jsonl'):
    try: x=json.loads(l)
    except: continue
    tk=x.get('ticker'); cp=x.get('cal_p'); a=x.get('ask'); b=x.get('bid')
    if tk not in res or cp is None or a is None or b is None or cp<0.80 or not (0<b<a<1) or not x.get('tip') or not x.get('logged_at'): continue
    lead=(T(x['tip'])-T(x['logged_at']))/3600
    if not (0<lead<=3): continue
    k=(tk,x.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,x)
rows=[]
for (tk,side),(lead,x) in last.items():
    y=1.0 if res[tk]==side else 0.0
    mid=(x['ask']+x['bid'])/2   # logged ask/bid are for the logged side
    rows.append(dict(y=y,cal=x['cal_p'],mid=mid,ask=x['ask'],mca=min(x['cal_p'],x['ask']),mcm=min(x['cal_p'],mid),m=x['sport']+':'+str(x['market']),d=x['tip'][:10]))
dates=sorted(set(r['d'] for r in rows)); half=dates[len(dates)//2]
A=['cal','mid','ask','mca','mcm']
def ll(L,c): return sum(-(r['y']*math.log(min(max(r[c],1e-4),1-1e-4))+(1-r['y'])*math.log(1-min(max(r[c],1e-4),1-1e-4))) for r in L)/len(L)
def rep(lbl,L):
    if len(L)<80: return
    P(f'  {lbl:30s} n={len(L):5d} logloss '+' '.join(f'{c}={ll(L,c):.4f}' for c in A)+' | hit-p '+' '.join(f'{c}={100*sum(r["y"]-r[c] for r in L)/len(L):+.1f}' for c in A))
P('dates',dates[0],'..',dates[-1],'split at',half,'arms: cal, mid, ask, mca=min(cal,ask), mcm=min(cal,mid)')
for lbl,L in [('first half',[r for r in rows if r['d']<half]),('second half',[r for r in rows if r['d']>=half]),('all',rows)]:
    P('==',lbl); rep('ALL',L)
    for m in sorted(set(r['m'] for r in L)): rep(m,[r for r in L if r['m']==m])
open('research/web_scout/scout287_min_cal_ask_check.out.txt','w').write('\n'.join(out)+'\n')
