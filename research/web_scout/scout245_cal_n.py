# scout245: does the calibrator's own sample size (cal_n) or method (cal_method) flag overconfident cal_p >=0.80 legs? forward tracker, settled; read-only, exploratory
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
    tk=r.get('ticker')
    if tk not in res or r.get('cal_p') is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]:
        a,b=r.get('ask'),r.get('bid'); mid=(a+b)/2 if (a is not None and b is not None and a>b) else None
        last[k]=(lead,r['cal_p'],r.get('cal_n') or 0,r.get('cal_method') or '?',r.get('sport'),r.get('market'),1 if res[tk][0]==r.get('side') else 0,res[tk][1][:10],r.get('game_id') or r.get('event'),mid,r.get('model_p'))
rows=[x for x in last.values() if x[1]>=0.80]
P('settled legs, last snapshot, cal_p>=0.80:',len(rows))
def rep(v,label):
    if len(v)<40: P(f'  {label:40s} n={len(v)} (too few)'); return
    y=np.array([x[6] for x in v],float); c=np.array([x[1] for x in v]); mp=np.array([x[10] if x[10] is not None else x[1] for x in v])
    mm=[x for x in v if x[9] is not None]; gm=np.mean([x[6]-x[9] for x in mm]) if mm else float('nan')
    d={}
    for x in v: d.setdefault(x[8],[]).append(x[6]-x[1])
    se=np.sqrt(sum(sum(z)**2 for z in d.values()))/len(v)
    P(f'  {label:40s} n={len(v):5d} games={len(d):4d} hit {100*y.mean():5.1f} cal_p {100*c.mean():5.1f} model_p {100*mp.mean():5.1f} | hit-cal {100*(y.mean()-c.mean()):+5.1f} (cl se {100*se:.1f}) hit-mid {100*gm:+5.1f}')
ns=np.array([x[2] for x in rows]); qs=np.quantile(ns,[1/3,2/3]); P('cal_n terciles cut at',qs.tolist())
for lo,hi,lab in [(-1,qs[0],'cal_n low'),(qs[0],qs[1],'cal_n mid'),(qs[1],1e12,'cal_n high')]:
    rep([x for x in rows if lo<x[2]<=hi],f'{lab} ({int(max(lo,0))}-{int(min(hi,1e9))})')
P('by cal_method (top 15 by n):')
from collections import Counter
for m,_ in Counter(x[3] for x in rows).most_common(15): rep([x for x in rows if x[3]==m],m)
P('shrink check: |model_p - cal_p| (how far the calibrator moved p):')
dd=np.array([abs((x[10] if x[10] is not None else x[1])-x[1]) for x in rows]); q2=np.quantile(dd,[1/3,2/3])
for lo,hi,lab in [(-1,q2[0],'small move'),(q2[0],q2[1],'mid move'),(q2[1],9,'big move')]:
    rep([x for x in rows if lo<abs((x[10] if x[10] is not None else x[1])-x[1])<=hi],lab)
open('research/web_scout/scout245_cal_n.out.txt','w').write('\n'.join(out)+'\n')

P('direction of calibrator move (cal_p - model_p):')
mv=lambda x:x[1]-(x[10] if x[10] is not None else x[1])
for lo,hi,lab in [(-9,-0.03,'cal lowered p by >3pp'),(-0.03,-0.005,'lowered 0.5-3pp'),(-0.005,0.005,'~unchanged'),(0.005,0.03,'raised 0.5-3pp'),(0.03,9,'raised >3pp')]:
    v=[x for x in rows if lo<mv(x)<=hi]; rep(v,lab)
    for m in ['alt_ladder_v1.leg_prob','cbb_rel:synthetic_alt_total','cbb_rel:synthetic_alt_spread']: rep([x for x in v if x[3]==m],'   '+m)
P('raised >3pp where model_p itself <0.80 (calibrator promotes into 80s):')
rep([x for x in rows if mv(x)>0.03 and (x[10] or 1)<0.80],'cal-promoted (model_p<.80)')
rep([x for x in rows if (x[10] or 0)>=0.80],'model_p>=.80 already')
days=sorted(set(x[7] for x in rows)); h=len(days)//2
rep([x for x in rows if mv(x)>0.03 and x[7]<days[h]],'raised>3pp first half'); rep([x for x in rows if mv(x)>0.03 and x[7]>=days[h]],'raised>3pp second half')
open('research/web_scout/scout245_cal_n.out.txt','w').write('\n'.join(out)+'\n')

