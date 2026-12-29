import json,sys,math,collections
import numpy as np
from scipy.optimize import milp,LinearConstraint,Bounds
sys.path.insert(0,'/workspace/master-betting/research/dabble_tracking/board'); import slip_estimator as se
E=json.load(open('elig_all.json'))
for x in E:
    m,k,c=se.leg_multiplier(x['dabble_decimal']); x['m']=m; x['k']=k; x['mc']=c; x['ev']=x['p_est']*m
def legal(x,pfloor,nhl_only_ok=True):
    if x['league']=='nfl': return False
    if x['pts05_less']: return False
    if x['p_est']<pfloor: return False
    return True
def solve(pfloor=0.0,alpha=0.0,nmin_nhl=0,nba_thr_more_cap=2,exclude=(),min_est=None,n=16):
    C=[x for x in E if legal(x,pfloor) and x['player'] not in exclude]
    N=len(C)
    cost=-np.array([math.log(x['ev'])+alpha*math.log(x['p_est']) for x in C])
    A=[];lo=[];hi=[]
    def add(ix,l,h):
        r=np.zeros(N); r[ix]=1; A.append(r);lo.append(l);hi.append(h)
    add(list(range(N)),n,n)
    for fn in (lambda c:c['player'],lambda c:(c['team'],c['stat'])):
        g=collections.defaultdict(list)
        for i,c in enumerate(C): g[fn(c)].append(i)
        for ix in g.values(): add(ix,0,1)
    add([i for i,c in enumerate(C) if c['league']=='nba' and c['stat']=='threes' and c['side']=='over' and c['line']==0.5] if False else [i for i,c in enumerate(C) if c['league']=='nba' and c['raw_type']=='three-made' and c['side']=='over' and float(c['line'])==0.5],0,nba_thr_more_cap)
    g=collections.defaultdict(list)
    for i,c in enumerate(C):
        if c['league']=='nba' and c['side']=='under': g[c['game']].append(i)
    for ix in g.values(): add(ix,0,2)
    if nmin_nhl: add([i for i,c in enumerate(C) if c['league']=='nhl'],nmin_nhl,n)
    if min_est:
        r=np.array([math.log(x['m']) for x in C]); A.append(r); lo.append(math.log(min_est/7000.0)); hi.append(1e9)
    res=milp(cost,constraints=LinearConstraint(np.array(A),lo,hi),integrality=np.ones(N),bounds=Bounds(0,1),options=dict(time_limit=60))
    if res.x is None: return None
    return [C[i] for i in range(N) if res.x[i]>0.5]
def summ(L):
    ms=[x['m'] for x in L]; e=se.estimate_slip(ms); j=math.prod(x['p_est'] for x in L)
    return dict(joint=j,est=e['estimate'],high=e['high'],ev=j*e['estimate'],ev_hi=j*e['high'],nhl=sum(x['league']=='nhl' for x in L),minp=min(x['p_est'] for x in L),boosts=e['boosts'],shields=e['shields'])
if __name__=='__main__':
    for pf in (0.0,0.40,0.45,0.50,0.55,0.60):
        for nm in (0,8):
            for me in (None,1.0):
                L=solve(pf,0,nm,min_est=me)
                if L is None: print(pf,nm,me,'infeasible'); continue
                s=summ(L); print(f"pfloor={pf} nhlmin={nm} min_est={me}: joint={s['joint']:.3e} est={s['est']:.2f} hi={s['high']:.1f} EV={s['ev']:.3e} EVhi={s['ev_hi']:.3e} nhl={s['nhl']} minp={s['minp']:.2f} b/s={s['boosts']}/{s['shields']}")
