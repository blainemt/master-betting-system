import json,math,collections,sys,itertools
from scipy.optimize import milp,LinearConstraint,Bounds
import numpy as np
d=json.load(open('pick_1209.json')); pool=d['pool']
def solve(cands,n=16,exclude=()):
    cands=[c for c in cands if c['player'] not in exclude]
    N=len(cands); cost=-np.array([math.log(c['rank_p']) for c in cands])
    A=[];lo=[];hi=[]
    # exactly n
    A.append(np.ones(N));lo.append(n);hi.append(n)
    for key,fn in (('p',lambda c:c['player']),('ts',lambda c:(c['team'],c['stat']))):
        g=collections.defaultdict(list)
        for i,c in enumerate(cands): g[fn(c)].append(i)
        for k,ix in g.items():
            r=np.zeros(N); r[ix]=1; A.append(r);lo.append(0);hi.append(1)
    res=milp(cost,constraints=LinearConstraint(np.array(A),lo,hi),integrality=np.ones(N),bounds=Bounds(0,1))
    return [cands[i] for i in range(N) if res.x[i]>0.5]
def show(L):
    for x in sorted(L,key=lambda x:(x['start_ts'],x['short'],x['team'],x['stat'])):
        print(f"{x['p_est']:.3f} rank={x['rank_p']:.3f} m={x['model_p']} nv={x['novig']:.3f} {x['short']} {x['player']} {x['team']} {x['raw_type']} {x['line']} {x['side']} f10={x['flag10']} skip={x.get('skipped_gap')}")
    print('joint p_est',math.prod(x['p_est'] for x in L),'joint rank',math.prod(x['rank_p'] for x in L))
if __name__=='__main__':
    strict=[x for x in pool if not x.get('skipped_gap')]
    print('STRICT'); S=solve(strict); show(S)
    print('RELAXED (flagged unexplained allowed)'); R=solve(pool); show(R)
