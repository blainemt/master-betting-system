# scout279: NHL player-points ladder anchor. For each near-tip settled NHL points leg, fit a Poisson lambda from the player's OTHER rungs
# (1+/2+/3+ points, near-tip mids, p 0.03-0.97, weight p(1-p)/max(spread,0.01)), price the leg, and compare with cal_p and the leg's own mid.
# Focus: wide books (spread >=4c), where #238 says the mid is a poor centre. read-only, exploratory, cluster se by game.
import json, math, numpy as np, pandas as pd
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
def sf(k,lam):  # P(N>=k)
    return 1-sum(math.exp(-lam)*lam**i/math.factorial(i) for i in range(int(k)))
def inv(k,p):
    lo,hi=1e-4,8.0
    for _ in range(60):
        m=(lo+hi)/2
        if sf(k,m)<p: lo=m
        else: hi=m
    return (lo+hi)/2
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('status') in ('finalized','settled') and x.get('result') in ('yes','no'): res[x['ticker']]=x['result']
last={}
for l in open('research/forward_tracker/log.jsonl'):
    if '"nhl"' not in l: continue
    try: x=json.loads(l)
    except: continue
    tk=x.get('ticker')
    if x.get('sport')!='nhl' or x.get('market')!='player_points' or tk not in res or x.get('threshold') is None: continue
    if not x.get('tip') or not x.get('logged_at'): continue
    lead=(T(x['tip'])-T(x['logged_at']))/3600
    if lead<=0 or lead>3: continue
    k=(tk,x.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,x)
rung={}
for (tk,side),(lead,x) in last.items():
    a,b=x.get('ask'),x.get('bid')
    if a is None or b is None or a<=b: continue
    p=(a+b)/2 if side=='yes' else 1-(a+b)/2
    key=(x['event'],x['player'])
    rung.setdefault(key,{}).setdefault(tk,[]).append((p,x['threshold'],a-b))
pr={k:{tk:(np.mean([v[0] for v in L]),L[0][1],min(v[2] for v in L)) for tk,L in d.items()} for k,d in rung.items()}
rows=[]
for (tk,side),(lead,x) in last.items():
    if side not in ('yes','no') or x.get('cal_p') is None: continue
    others=[(p,th,sp) for t,(p,th,sp) in pr.get((x['event'],x['player']),{}).items() if t!=tk and 0.03<=p<=0.97]
    if not others: continue
    w=np.array([p*(1-p)/max(sp,0.01) for p,_,sp in others]); lam=float((w*np.array([inv(th,p) for p,th,_ in others])).sum()/w.sum())
    py=sf(x['threshold'],lam); pl=py if side=='yes' else 1-py
    a,b=x.get('ask'),x.get('bid')
    if a is None or b is None or a<=b: continue
    rows.append(dict(y=1.0 if res[tk]==side else 0.0,cp=x['cal_p'],mp=x.get('model_p'),pl=pl,mid=(a+b)/2,ask=a,sp=a-b,side=side,th=x['threshold'],g=x['event'],nr=len(others)))
D=pd.DataFrame(rows)
P('NHL points legs with >=1 other usable rung:',len(D),'games',D.g.nunique(),'threshold mix',D.th.value_counts().to_dict())
def clse(v,g):
    m=v.mean(); s=pd.DataFrame({'e':v-m,'g':g}).groupby('g').e.sum(); return m, math.sqrt((s**2).sum())/len(v)
def ll(p,y): p=np.clip(p,0.005,0.995); return float(-(y*np.log(p)+(1-y)*np.log(1-p)).mean())
for lbl,M in [('all spreads',D),('wide >=4c',D[D.sp>=0.04]),('tight <4c',D[D.sp<0.04])]:
    S=M[M.cp>=0.75]
    if len(S)<40: P(lbl,'too few',len(S)); continue
    P(f'== {lbl}, cal_p>=0.75 n={len(S)} games {S.g.nunique()}: hit {100*S.y.mean():.1f} | log loss cp={ll(S.cp.values,S.y.values):.4f} pl={ll(S.pl.values,S.y.values):.4f} mid={ll(S.mid.values,S.y.values):.4f} | hit-p '+' '.join(f'{a} {100*clse(S.y-S[a],S.g)[0]:+.1f}({100*clse(S.y-S[a],S.g)[1]:.1f})' for a in ['cp','pl','mid']))
    for arm in ['cp','pl','mid']:
        t=M[M[arm]>=0.80]
        if len(t)>=40: m,se=clse(t.y-t[arm],t.g); P(f'   own>=0.80 {arm:3s} n={len(t):5d} hit {100*t.y.mean():5.1f} p {100*t[arm].mean():5.1f} hit-p {100*m:+5.1f} (se {100*se:.1f}) hit-ask {100*(t.y-t.ask).mean():+5.1f}')
B=D[(D.mid>=0.80)&(D.mid<=0.97)].copy(); B['d']=B.pl-B.mid
P('== mid 0.80-0.97: does Poisson-fit minus own mid predict hit-ask?')
for lo,hi in [(-1,-0.04),(-0.04,-0.015),(-0.015,0.015),(0.015,0.04),(0.04,1)]:
    t=B[(B.d>=lo)&(B.d<hi)]
    if len(t)>=40: m,se=clse(t.y-t.mid,t.g); P(f'  pl-mid [{lo},{hi}): n={len(t):4d} wide share {100*(t.sp>=0.04).mean():3.0f}% hit-mid {100*m:+5.1f} (se {100*se:.1f}) hit-ask {100*(t.y-t.ask).mean():+5.1f}')
open('research/web_scout/scout279_nhl_points_poisson_ladder.out.txt','w').write('\n'.join(out)+'\n')
