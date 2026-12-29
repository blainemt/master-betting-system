import json,collections,math,sys
import numpy as np
from scipy.optimize import milp,LinearConstraint,Bounds
import opt_new as o
se=o.se
def ok(x):
    return o.legal(x,0) and not (x['league']=='nba' and x['raw_type']=='three-made' and x['side']=='over' and float(x['line'])==0.5)
POOL=[x for x in o.E if ok(x)]
def solve(pfloor=0.0,min_est=None,n=16,exclude=(),obj='p',nhl_only=False,min_p_soft=None):
    C=[x for x in POOL if x['p_est']>=pfloor and x['player'] not in exclude]
    N=len(C); A=[];lo=[];hi=[]
    def add(ix,l,h):
        r=np.zeros(N); r[ix]=1; A.append(r);lo.append(l);hi.append(h)
    add(list(range(N)),n,n)
    for fn in (lambda c:c['player'],lambda c:(c['team'],c['stat'])):
        g=collections.defaultdict(list)
        for i,c in enumerate(C): g[fn(c)].append(i)
        for ix in g.values(): add(ix,0,1)
    g=collections.defaultdict(list)
    for i,c in enumerate(C):
        if c['league']=='nba' and c['side']=='under': g[c['game']].append(i)
    for ix in g.values(): add(ix,0,2)
    if min_est:
        A.append(np.array([math.log(x['m']) for x in C])); lo.append(math.log(min_est/7000.0)); hi.append(1e9)
    cost=-np.array([math.log(x['p_est']) for x in C])
    res=milp(cost,constraints=LinearConstraint(np.array(A),lo,hi),integrality=np.ones(N),bounds=Bounds(0,1),options=dict(time_limit=120))
    if res.x is None: return None
    return [C[i] for i in range(N) if res.x[i]>0.5]
def summ(L):
    ms=[x['m'] for x in L]; e=se.estimate_slip(ms); j=math.prod(x['p_est'] for x in L)
    return dict(joint=j,est=e['estimate'],high=e['high'],ev=j*e['estimate'],evh=j*e['high'],minp=min(x['p_est'] for x in L),nhl=sum(x['league']=='nhl' for x in L),less=sum(x['side']=='under' for x in L),ms=sorted(x['m'] for x in L))
if __name__=='__main__':
    L=solve(0.0); s=summ(L); print('START (max joint, no payout constraint)',s)
    for x in sorted(L,key=lambda x:(x['league']!='nhl',x['start_ts'])): print(' ',x['p_est'],x['m'],x['league'],x['short'],x['player'],x['raw_type'],x['line'],x['side'])
    for pf in (0.62,0.60,0.58,0.55,0.0):
        for me in (None,1.0):
            L=solve(pf,me)
            if L is None: print(pf,me,'infeasible'); continue
            s=summ(L); print(pf,me,{k:(round(v,6) if isinstance(v,float) else v) for k,v in s.items()})
