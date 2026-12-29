import json,math,collections,numpy as np
from scipy.optimize import milp,LinearConstraint,Bounds
import cand as c
se=c.se
START=c.solve(0.0); SK={(x['player'],x['raw_type'],x['line'],x['side']) for x in START}
def key(x): return (x['player'],x['raw_type'],x['line'],x['side'])
def solve_min_swap(pfloor,min_est=1.0,W=100.0):
    C=[x for x in c.POOL if x['p_est']>=pfloor]; N=len(C); A=[];lo=[];hi=[]
    def add(ix,l,h):
        r=np.zeros(N); r[ix]=1; A.append(r);lo.append(l);hi.append(h)
    add(list(range(N)),16,16)
    for fn in (lambda q:q['player'],lambda q:(q['team'],q['stat'])):
        g=collections.defaultdict(list)
        for i,q in enumerate(C): g[fn(q)].append(i)
        for ix in g.values(): add(ix,0,1)
    g=collections.defaultdict(list)
    for i,q in enumerate(C):
        if q['league']=='nba' and q['side']=='under': g[q['game']].append(i)
    for ix in g.values(): add(ix,0,2)
    A.append(np.array([math.log(x['m']) for x in C])); lo.append(math.log(min_est/7000.0)); hi.append(1e9)
    cost=np.array([-math.log(x['p_est'])-(W if key(x) in SK else 0) for x in C])
    r=milp(cost,constraints=LinearConstraint(np.array(A),lo,hi),integrality=np.ones(N),bounds=Bounds(0,1),options=dict(time_limit=120))
    return [C[i] for i in range(N) if r.x[i]>0.5]
if __name__=="__main__":
  for pf in (0.62,0.0):
      L=solve_min_swap(pf); s=c.summ(L); sw=16-len({key(x) for x in L}&SK)
      print(pf,'swaps',sw,{k:(round(v,6) if isinstance(v,float) else v) for k,v in s.items()})
      print('  out:',[ (x['player'],x['raw_type'],x['line'],x['side'],x['p_est'],x['m']) for x in START if key(x) not in {key(y) for y in L}])
      print('  in:',[ (x['player'],x['raw_type'],x['line'],x['side'],x['p_est'],x['m']) for x in L if key(x) not in SK])
  L=c.solve(0.62,1.0); sw=16-len({key(x) for x in L}&SK); print('maxjoint floor.62 swaps',sw)
  print('  out:',[ (x['player'],x['raw_type'],x['line'],x['side'],x['p_est'],x['m']) for x in START if key(x) not in {key(y) for y in L}])
  print('  in:',[ (x['player'],x['raw_type'],x['line'],x['side'],x['p_est'],x['m']) for x in L if key(x) not in SK])
  