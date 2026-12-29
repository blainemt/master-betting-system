# scout id 286: does model staleness (logged_at - model_generated) explain the #285 active-leg miss? Settled tracker legs cal_p>=0.80, last snapshot <=3h before tip. read-only, exploratory.
import json, math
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
last={}
for l in open('research/forward_tracker/log.jsonl'):
    try: x=json.loads(l)
    except: continue
    tk=x.get('ticker'); cp=x.get('cal_p'); a=x.get('ask')
    if tk not in res or cp is None or a is None or cp<0.80 or not (0<a<1) or not x.get('tip') or not x.get('logged_at') or not x.get('model_generated'): continue
    lead=(T(x['tip'])-T(x['logged_at']))/3600
    if not (0<lead<=3): continue
    k=(tk,x.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,x)
B=[(0,2),(2,6),(6,12),(12,24),(24,1e9)]
for mk in ['ALL','ncaab:total','ncaab:spread','nba','nhl']:
    P('==',mk)
    for lo,hi in B:
        n=h=a=c=act=0; ha=ca=0; gs=set()
        for (tk,side),(lead,x) in last.items():
            m=x['sport']+':'+str(x['market'])
            if mk!='ALL' and not (m==mk or x['sport']==mk): continue
            age=(T(x['logged_at'])-T(x['model_generated']))/3600
            if not (lo<=age<hi): continue
            hit=1.0 if res[tk]==side else 0.0
            n+=1; h+=hit; a+=x['ask']; c+=x['cal_p']; gs.add(str(x.get('game_id')))
            if x['cal_p']-x['ask']-(x.get('fee') or 0)>0: act+=1; ha+=hit; ca+=x['cal_p']-x['ask']
        if n<40: continue
        hr=h/n; se=math.sqrt(hr*(1-hr)/n)
        P(f'  model age {lo:>3}-{hi if hi<1e9 else "inf":>3}h n={n:5d} games={len(gs):4d} hit {100*hr:5.1f} cal {100*c/n:5.1f} ask {100*a/n:5.1f} hit-cal {100*(h-c)/n:+5.1f} hit-ask {100*(h-a)/n:+5.1f} (se {100*se:.1f}) active share {100*act/n:4.1f}%')
open('research/web_scout/scout286_model_staleness.out.txt','w').write('\n'.join(out)+'\n')
