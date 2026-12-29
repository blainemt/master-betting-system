# Scout 218: read-only. #211 found NB invalid for NFL yardage floors (r hits its bound). Try a hurdle log-normal for receiving yards:
# P(Y>=t) = (1-pi0) * S_LN(t; m, s), pi0 = P(0 catches) from the same game's receptions NB (r=17.02), s fit per yds-line bucket on 2023-24, m solved from the main yds line + no-vig price. Hold out 2025.
import pandas as pd, numpy as np
from scipy.stats import nbinom, norm
from scipy.optimize import minimize_scalar
def nbsf(k,mu,r): return nbinom.sf(np.asarray(k)-1,r,r/(r+np.asarray(mu)))
def solve_nb(line,p,r):
    k=np.floor(line)+1; lo=np.full(len(p),0.001); hi=np.full(len(p),40.0)
    for _ in range(60):
        m=(lo+hi)/2; up=nbsf(k,m,r)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def lnsf(t,m,s): return norm.sf((np.log(np.maximum(t,1e-9))-m)/s)
def solve_m(line,p,pi0,s):
    tgt=np.clip(p/(1-pi0),1e-4,0.9999); return np.log(line)-s*norm.isf(tgt)  # S_LN(line)=tgt
def cl(x,e):
    gg=x.assign(e=e).groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1))
key=['gid','pid','market']; R=17.02
Q=pd.read_pickle('data/engine/quotes_nfl.pkl'); Q=Q[Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)&Q.modal].copy()
mod=Q.groupby(key).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
rc=mod[mod.market=='player_receptions'].copy(); rc['mu_rec']=solve_nb(rc.line.values,rc.p.values,np.full(len(rc),R)); rc['pi0']=nbinom.pmf(0,R,R/(R+rc.mu_rec))
y=mod[mod.market=='player_reception_yds'].merge(rc[['gid','pid','pi0']],on=['gid','pid'],how='inner')
y=y[(y.p/(1-y.pi0))<0.999].copy()
y['lb']=pd.cut(y.line,[0,25,40,60,500],labels=['<25','25-40','40-60','60+'])
print('rec-yds rows with rec line',len(y),'seasons',sorted(y.season.unique()),'pi0 mean',round(y.pi0.mean(),3))
tr=y[y.season<=2024]; S={}
for b,g in tr.groupby('lb',observed=True):
    def nll(s):
        m=solve_m(g.line.values,g.p.values,g.pi0.values,s); a=g.actual.values
        pos=a>0; ll=np.where(pos,np.log(1-g.pi0.values)+norm.logpdf((np.log(np.maximum(a,1e-9))-m)/s)-np.log(s*np.maximum(a,1e-9)),np.log(np.maximum(g.pi0.values,1e-9)+0))
        # zero yards with >=1 catch is rare; treat any 0 as the hurdle mass
        return -ll.mean()
    S[b]=float(minimize_scalar(nll,bounds=(0.2,2.0),method='bounded').x)
print('fitted LN sigma by yds-line bucket (2023-24):',{k:round(v,3) for k,v in S.items()})
y['s']=y.lb.map(S).astype(float); y['m']=solve_m(y.line.values,y.p.values,y.pi0.values,y.s.values)
rows=[]
for o in range(0,40):
    t=y.copy(); t['thr']=np.floor(t.line)+1-5*o; t=t[t.thr>=1]; t['pm']=(1-t.pi0)*lnsf(t.thr-0.5,t.m,t.s); rows.append(t)
L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(key).tail(1).copy(); L['y']=(L.actual>=L.thr).astype(int)
print('== rec-yds floors p 0.80-0.95 (hurdle log-normal); gap = hit - p (pp), game-clustered se')
for per,x in [('fit 2023-24',L[L.season<=2024]),('holdout 2025',L[L.season==2025])]:
    a=cl(x,x.y-x.pm); print(f'  {per:12s} n={len(x)} p={x.pm.mean():.4f} hit={x.y.mean():.4f} gap={100*a[0]:+.2f} se={100*a[1]:.2f} | mean thr {x.thr.mean():.1f} vs line {x.line.mean():.1f}')
    for b in ['<25','25-40','40-60','60+']:
        z=x[x.lb==b]
        if len(z)>=60: a=cl(z,z.y-z.pm); print(f'     line {b:6s} n={len(z)} p={z.pm.mean():.3f} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
    for lo,hi in [(0.80,0.85),(0.85,0.90),(0.90,0.95)]:
        z=x[(x.pm>=lo)&(x.pm<hi)]
        if len(z)>=60: a=cl(z,z.y-z.pm); print(f'     p[{lo},{hi}) n={len(z)} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
# sanity: does the model reproduce the main line? main over hit vs p
y['ym']=(y.actual>y.line).astype(int)
for per,x in [('2023-24',y[y.season<=2024]),('2025',y[y.season==2025])]:
    a=cl(x,x.ym-x.p); print(f'  main over {per}: n={len(x)} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
print('-- zero-yard check: actual share of 0 yards vs model pi0, and floor misses that were zero-catch games')
for per,x in [('2023-24',y[y.season<=2024]),('2025',y[y.season==2025])]:
    print(f'  {per}: actual P(yds<=0)={(x.actual<=0).mean():.4f} model pi0={x.pi0.mean():.4f} n={len(x)}')
for per,x in [('2023-24',L[L.season<=2024]),('2025',L[L.season==2025])]:
    miss=x[x.y==0]; print(f'  floors {per}: misses={len(miss)} of which 0 yds={(miss.actual<=0).mean():.3f}; model miss mass from pi0 = {x.pi0.mean():.4f} vs actual 0-yd rate {(x.actual<=0).mean():.4f}')
