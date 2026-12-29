# scout273: decompose #271's CBB total over-side bias. Is it in model_p (the distribution) or added by the calibrator (cal_p)?
# And does it grow with the total level (threshold) or with distance from the ladder's ~50% rung (proxy for the market's median total)?
# read-only, exploratory. Near-tip (<=3h) last snapshot, settled, Dec 2026 tracker.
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
last={}; evq={}
for l in open('research/forward_tracker/log.jsonl'):
    if '"ncaab"' not in l or '"total"' not in l: continue
    try: r=json.loads(l)
    except: continue
    if r.get('sport')!='ncaab' or r.get('market')!='total' or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3: continue
    a,b=r.get('ask'),r.get('bid')
    if r.get('side')=='yes' and a is not None and b is not None and a>b and r.get('threshold') is not None:
        evq.setdefault(r['event'],{})[r['threshold']]=((a+b)/2,lead)
    tk=r.get('ticker')
    if tk not in res or r.get('cal_p') is None or r.get('model_p') is None: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,r)
def med(ev):
    q=evq.get(ev)
    if not q or len(q)<3: return None
    pts=sorted(q.items())
    for (t1,(m1,_)),(t2,(m2,_)) in zip(pts,pts[1:]):
        if m1>=0.5>=m2 and m1>m2: return t1+(m1-0.5)/(m1-m2)*(t2-t1)
    return None
rows=[]
for (tk,side),(lead,r) in last.items():
    if side not in ('yes','no') or r['cal_p']<0.75: continue
    over=(side=='yes'); m=med(r['event'])
    rows.append(dict(y=1.0 if res[tk]==side else 0.0,cp=r['cal_p'],mp=r['model_p'],over=over,th=r['threshold'],med=m,g=r.get('game_id') or r['event']))
P('legs',len(rows),'with ladder median',sum(x['med'] is not None for x in rows))
def rep(v,lbl):
    if len(v)<40: P(f'  {lbl:36s} n={len(v)} (too few)'); return
    d={}
    for x in v: d.setdefault(x['g'],[]).append(x['y']-x['cp'])
    m=np.mean([x['y']-x['cp'] for x in v]); se=np.sqrt(sum((sum(z)-m*len(z))**2 for z in d.values()))/len(v)
    P(f'  {lbl:36s} n={len(v):5d} hit {100*np.mean([x["y"] for x in v]):5.1f} model_p {100*np.mean([x["mp"] for x in v]):5.1f} cal_p {100*np.mean([x["cp"] for x in v]):5.1f} hit-model {100*np.mean([x["y"]-x["mp"] for x in v]):+5.1f} hit-cal {100*m:+5.1f} (cl se {100*se:.1f})')
for s,lbl in ((True,'OVER'),(False,'UNDER')):
    v=[x for x in rows if x['over']==s]; P(f'== {lbl} side'); rep(v,'all')
    q=np.quantile([x['th'] for x in v],[1/3,2/3])
    rep([x for x in v if x['th']<=q[0]],f'threshold <= {q[0]:.1f}'); rep([x for x in v if q[0]<x['th']<=q[1]],f'threshold {q[0]:.1f}-{q[1]:.1f}'); rep([x for x in v if x['th']>q[1]],f'threshold > {q[1]:.1f}')
    w=[x for x in v if x['med'] is not None]
    for lo,hi in [(0,6),(6,10),(10,15),(15,99)]:
        rep([x for x in w if lo<=abs(x['th']-x['med'])<hi],f'|rung - ladder median| {lo}-{hi}')
open('research/web_scout/scout273_cbb_total_bias_decomp.out.txt','w').write('\n'.join(out)+'\n')
