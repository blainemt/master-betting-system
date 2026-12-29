"""Dec 11 payout-aware selector: maximize joint p_est (log) s.t. est all-hit >= 1.0x (slip_estimator), 16 legs,
1 leg/player, 1 leg per team per stat, NBA threes More 0.5 <= 2 (cap2: z<-1.5), any leg type <= 6 (avoid one-market slip),
NBA unders <= 2 per game (prior builder rule), NHL points Less 0.5 excluded unless needed (unverified, likely missing)."""
import json,sys,math,collections
import numpy as np
from scipy.optimize import milp,LinearConstraint,Bounds
sys.path.insert(0,'/workspace/master-betting/research/dabble_tracking/board'); import slip_estimator as se
E=json.load(open('elig_all.json'))
for x in E:
    m,k,c=se.leg_multiplier(x['dabble_decimal']); x['m']=m; x['k']=k; x['mc']=c
    x['ltype']=f"{x['league']} {x['stat']} {'more' if x['side']=='over' else 'less'} {float(x['line']):g}"
def solve(pfloor=0.55,min_est=1.0,exclude=(),allow_pts05=False,type_cap=6,n=16,obj='p'):
    C=[x for x in E if x['p_est']>=pfloor and x['player'] not in exclude and (allow_pts05 or not x['pts05_less'])]
    N=len(C); A=[];lo=[];hi=[]
    def add(ix,l,h):
        if not ix: return
        r=np.zeros(N); r[ix]=1; A.append(r);lo.append(l);hi.append(h)
    add(list(range(N)),n,n)
    for fn in (lambda c:c['player'],lambda c:(c['team'],c['stat'])):
        g=collections.defaultdict(list)
        for i,c in enumerate(C): g[fn(c)].append(i)
        for ix in g.values(): add(ix,0,1)
    add([i for i,c in enumerate(C) if c['ltype']=='nba threes more 0.5'],0,2)
    g=collections.defaultdict(list)
    for i,c in enumerate(C): g[c['ltype']].append(i)
    for ix in g.values(): add(ix,0,type_cap)
    g=collections.defaultdict(list)
    for i,c in enumerate(C):
        if c['league']=='nba' and c['side']=='under': g[c['game']].append(i)
    for ix in g.values(): add(ix,0,2)
    if min_est:
        A.append(np.array([math.log(x['m']) for x in C])); lo.append(math.log(min_est/7000.0)); hi.append(1e9)
    rank=[x['p_est']-(0.10 if x['pts05_less'] else 0) for x in C]
    cost=-np.array([math.log(max(r,1e-3))+(math.log(x['m']) if obj=='ev' else 0) for r,x in zip(rank,C)])
    res=milp(cost,constraints=LinearConstraint(np.array(A),lo,hi),integrality=np.ones(N),bounds=Bounds(0,1),options=dict(time_limit=120))
    if res.x is None: return None
    return [C[i] for i in range(N) if res.x[i]>0.5]
def summ(L):
    ms=[x['m'] for x in L]; e=se.estimate_slip(ms); j=math.prod(x['p_est'] for x in L)
    return dict(joint=j,est=e['estimate'],high=e['high'],ev=j*e['estimate'],minp=min(x['p_est'] for x in L),nhl=sum(x['league']=='nhl' for x in L),
                types=collections.Counter(x['ltype'] for x in L).most_common(3),ge80=sum(x['p_est']>=0.8 for x in L))
if __name__=='__main__':
    print(collections.Counter(x['m'] for x in E if x['league']!='nfl'))
    for pf in (0.60,0.58,0.55,0.50,0.0):
        for me in (None,1.0,2.0):
            for ob in ('p','ev'):
                L=solve(pf,me,obj=ob)
                if L is None: print(pf,me,ob,'infeasible'); continue
                s=summ(L); print(pf,me,ob,{k:(round(v,6) if isinstance(v,float) else v) for k,v in s.items()})
def solve_w(pfloor=0.55,w=1.0,min_est=1.0,exclude=(),type_cap=6,caps=None,side_cap=10):
    global _w
    C=[x for x in E if x['p_est']>=pfloor and x['player'] not in exclude and not x['pts05_less']]
    N=len(C); A=[];lo=[];hi=[]
    def add(ix,l,h):
        if not ix: return
        r=np.zeros(N); r[ix]=1; A.append(r);lo.append(l);hi.append(h)
    add(list(range(N)),16,16)
    for fn in (lambda c:c['player'],lambda c:(c['team'],c['stat']),lambda c:c['ltype']):
        g=collections.defaultdict(list)
        for i,c in enumerate(C): g[fn(c)].append(i)
        for ix in g.values(): add(ix,0,1 if fn(C[ix[0]])!=C[ix[0]]['ltype'] else type_cap)
    add([i for i,c in enumerate(C) if c['ltype']=='nba threes more 0.5'],0,2)
    for lt,cap in (caps or {}).items(): add([i for i,c in enumerate(C) if c['ltype']==lt],0,cap)
    for sd in ('over','under'): add([i for i,c in enumerate(C) if c['side']==sd],0,side_cap)  # Dec 17: avoid mostly-one-side slip (coach note re 14/16 Less)
    g=collections.defaultdict(list)
    for i,c in enumerate(C):
        if c['league']=='nba' and c['side']=='under': g[c['game']].append(i)
    for ix in g.values(): add(ix,0,2)
    A.append(np.array([math.log(x['m']) for x in C])); lo.append(math.log(min_est/7000.0)); hi.append(1e9)
    cost=-np.array([math.log(x['p_est'])+w*math.log(x['m']) for x in C])
    res=milp(cost,constraints=LinearConstraint(np.array(A),lo,hi),integrality=np.ones(N),bounds=Bounds(0,1),options=dict(time_limit=120))
    return None if res.x is None else [C[i] for i in range(N) if res.x[i]>0.5]
def p_exact(ps,k):
    d=[1.0]
    for p in ps:
        n=[0.0]*(len(d)+1)
        for i,v in enumerate(d): n[i]+=v*(1-p); n[i+1]+=v*p
        d=n
    return d[k]
def full_ev(L):
    s=summ(L); ps=[x['p_est'] for x in L]; b15=s['est']*250/10000
    return dict(s, p15=p_exact(ps,15), pay15=round(b15,3), ev_total=s['joint']*s['est']+p_exact(ps,15)*b15)
