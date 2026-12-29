# scout id 285: active-leg criterion (arXiv 2603.26620, Long: under multiplicative parlay pricing a parlay is Kelly-active iff each leg is active alone).
# Test on forward-tracker settled legs with cal_p>=0.80: legs with positive single-leg edge (cal_p - ask - fee > 0) vs non-positive, hit minus ask, by lead window and market. read-only, exploratory.
import json, math, sys
from datetime import datetime
from collections import defaultdict
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('status') in ('finalized','settled') and x.get('result') in ('yes','no'): res[x['ticker']]=x['result']
W=[(0,3),(3,8),(8,36)]
last={w:{} for w in W}
for l in open('research/forward_tracker/log.jsonl'):
    try: x=json.loads(l)
    except: continue
    tk=x.get('ticker'); cp=x.get('cal_p'); a=x.get('ask')
    if tk not in res or cp is None or a is None or not x.get('tip') or not x.get('logged_at'): continue
    if cp<0.80 or a<=0 or a>=1: continue
    lead=(T(x['tip'])-T(x['logged_at']))/3600
    for w in W:
        if w[0]<lead<=w[1]:
            k=(tk,x.get('side'))
            if k not in last[w] or lead<last[w][k][0]: last[w][k]=(lead,x)
for w in W:
    P(f'== lead {w[0]}-{w[1]}h, legs with cal_p>=0.80 (last snapshot in window)')
    agg=defaultdict(lambda: [0,0.0,0.0,0.0,set()])
    for (tk,side),(lead,x) in last[w].items():
        hit=1.0 if res[tk]==side else 0.0
        fee=x.get('fee') or 0.0
        e=x['cal_p']-x['ask']-fee
        grp='active(edge>0)' if e>0 else 'inactive(edge<=0)'
        for key in [('ALL',grp),(x['sport']+':'+str(x['market']),grp)]:
            A=agg[key]; A[0]+=1; A[1]+=hit; A[2]+=x['ask']; A[3]+=x['cal_p']; A[4].add(str(x.get('game_id')))
    for key in sorted(agg):
        n,h,a,c,gs=agg[key]
        if n<40: continue
        hr=h/n; se=math.sqrt(hr*(1-hr)/n) if 0<hr<1 else 0
        P(f'  {key[0]:28s} {key[1]:18s} n={n:5d} games={len(gs):4d} hit {100*hr:5.1f} ask {100*a/n:5.1f} cal {100*c/n:5.1f} hit-ask {100*(h-a)/n:+5.1f} (se {100*se:.1f}) hit-cal {100*(h-c)/n:+5.1f}')
open('research/web_scout/scout285_active_leg_criterion.out.txt','w').write('\n'.join(out)+'\n')
