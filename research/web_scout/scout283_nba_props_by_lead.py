# scout283 (nbaprops): entry-lead re-run of an earlier scout script; lead window from argv. Original header:
# scout: NBA prop ladder smoother. For each near-tip settled NBA prop leg (points/rebounds/assists/threes), fit logit(p_yes) = a + b*threshold
# on the player's OTHER rungs (near-tip mids, p 0.02-0.98, weight p(1-p)), leave-one-out, and price the leg. Compare with cal_p and its own mid,
# and test whether averaging cal_p with the smoother beats the mid (NBA is the one market where #246 kept model weight). read-only, exploratory.
import json, math, numpy as np, pandas as pd
from datetime import datetime
import sys
LO,HI=float(sys.argv[1]),float(sys.argv[2])
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
lg=lambda p: math.log(p/(1-p)); ex=lambda z: 1/(1+math.exp(-z))
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('status') in ('finalized','settled') and x.get('result') in ('yes','no'): res[x['ticker']]=x['result']
last={}
for l in open('research/forward_tracker/log.jsonl'):
    if '"nba"' not in l: continue
    try: x=json.loads(l)
    except: continue
    tk=x.get('ticker')
    if x.get('sport')!='nba' or not str(x.get('market','')).startswith('player_') or tk not in res or x.get('threshold') is None: continue
    if not x.get('tip') or not x.get('logged_at'): continue
    lead=(T(x['tip'])-T(x['logged_at']))/3600
    if lead<=LO or lead>HI: continue
    k=(tk,x.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,x)
rung={}
for (tk,side),(lead,x) in last.items():
    a,b=x.get('ask'),x.get('bid')
    if a is None or b is None or a<=b: continue
    p=(a+b)/2 if side=='yes' else 1-(a+b)/2
    rung.setdefault((x['event'],x['player'],x['market']),{}).setdefault(tk,[]).append((p,x['threshold']))
pr={k:{tk:(np.mean([v[0] for v in L]),L[0][1]) for tk,L in d.items()} for k,d in rung.items()}
rows=[]
for (tk,side),(lead,x) in last.items():
    if side not in ('yes','no') or x.get('cal_p') is None: continue
    o=[(p,th) for t,(p,th) in pr.get((x['event'],x['player'],x['market']),{}).items() if t!=tk and 0.02<=p<=0.98]
    if len(o)<2 or len(set(th for _,th in o))<2: continue
    w=np.array([p*(1-p) for p,_ in o]); X=np.c_[np.ones(len(o)),[th for _,th in o]]; z=np.array([lg(p) for p,_ in o])
    beta=np.linalg.lstsq(X*np.sqrt(w)[:,None],z*np.sqrt(w),rcond=None)[0]
    if beta[1]>=0: continue  # ladder must slope down
    py=ex(beta[0]+beta[1]*x['threshold']); pl=py if side=='yes' else 1-py
    a,b=x.get('ask'),x.get('bid')
    if a is None or b is None or a<=b: continue
    mid=(a+b)/2
    rows.append(dict(mk=x['market'].replace('player_',''),y=1.0 if res[tk]==side else 0.0,cp=x['cal_p'],pl=pl,mid=mid,ask=a,sp=a-b,side=side,g=x['event'][-11:],day=x['tip'][:10]))
D=pd.DataFrame(rows); D['avg']=(D.cp+D.pl)/2; D['avgm']=(D.cp+D.mid)/2
P('NBA prop legs with >=2 other rungs:',len(D),'games',D.g.nunique(),'days',D.day.min(),'to',D.day.max(),'markets',D.mk.value_counts().to_dict())
def clse(v,g):
    m=v.mean(); s=pd.DataFrame({'e':v-m,'g':g}).groupby('g').e.sum(); return m, math.sqrt((s**2).sum())/len(v)
def ll(p,y): p=np.clip(np.asarray(p,float),0.005,0.995); return float(-(y*np.log(p)+(1-y)*np.log(1-p)).mean())
arms=['cp','pl','mid','avg','avgm']
for mk in ['all']+sorted(D.mk.unique()):
    M=D if mk=='all' else D[D.mk==mk]; S=M[M.cp>=0.75]
    if len(S)<60: continue
    P(f'== {mk}: cal_p>=0.75 n={len(S)} games {S.g.nunique()} hit {100*S.y.mean():.1f} | log loss '+' '.join(f'{a}={ll(S[a],S.y.values):.4f}' for a in arms))
    P('     hit-p '+' '.join(f'{a} {100*clse(S.y-S[a],S.g)[0]:+.1f}({100*clse(S.y-S[a],S.g)[1]:.1f})' for a in arms))
P('== own >=0.80 selection (all markets)')
for arm in arms:
    t=D[D[arm]>=0.80]; m,se=clse(t.y-t[arm],t.g)
    P(f'   {arm:4s} n={len(t):5d} hit {100*t.y.mean():5.1f} p {100*t[arm].mean():5.1f} hit-p {100*m:+5.1f} (se {100*se:.1f}) hit-ask {100*(t.y-t.ask).mean():+5.1f}')
P('== split-half stability (log loss, cal_p>=0.75): first half days vs second half')
days=sorted(D.day.unique()); h1=set(days[:len(days)//2])
for nm,M in [('first',D[D.day.isin(h1)]),('second',D[~D.day.isin(h1)])]:
    S=M[M.cp>=0.75]; P(f'   {nm} n={len(S)} '+' '.join(f'{a}={ll(S[a],S.y.values):.4f}' for a in arms))
open(f'research/web_scout/scout283_nbaprops_lead_{LO}-{HI}h.out.txt','w').write('\n'.join(out)+'\n')
