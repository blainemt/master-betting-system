# Scout 217: read-only. NFL analog of #215/#216: does a player's yardage line relative to his receptions line (yards per catch = depth of target) flag receptions-floor risk?
# quotes_nfl.pkl 2023-25 near-close modal; receptions NB r fit on 2023-24 (as #191/#211); floors p 0.80-0.95 one per player-game.
import pandas as pd, numpy as np
from scipy.stats import nbinom
from scipy.optimize import minimize_scalar
def sf(k,mu,r): return nbinom.sf(np.asarray(k)-1,r,r/(r+np.asarray(mu)))
def solve(line,p,r):
    k=np.floor(line)+1; lo=np.full(len(p),0.001); hi=np.full(len(p),40.0)
    for _ in range(60):
        m=(lo+hi)/2; up=sf(k,m,r)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def cl(x,e):
    gg=x.assign(e=e).groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1))
key=['gid','pid','market']
Q=pd.read_pickle('data/engine/quotes_nfl.pkl'); print('markets',Q.market.unique().tolist(),'seasons',sorted(Q.season.unique()))
Q=Q[Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)&Q.modal].copy()
mod=Q.groupby(key).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
rec=mod[mod.market=='player_receptions'].copy()
tr=rec[rec.season<=rec.season.min()+1]
def nll(lr):
    r=np.exp(lr); mu=solve(tr.line.values,tr.p.values,r); return -nbinom.logpmf(tr.actual.values.astype(int),r,r/(r+mu)).mean()
r=float(np.exp(minimize_scalar(nll,bounds=(np.log(0.3),np.log(500)),method='bounded').x)); print('receptions NB r',round(r,2))
rec['mu']=solve(rec.line.values,rec.p.values,np.full(len(rec),r))
yl=mod[mod.market=='player_reception_yds'][['gid','pid','line']].rename(columns={'line':'yds_line'})
rows=[]
for o in range(0,12):
    t=rec.copy(); t['thr']=np.floor(t.line)+1-o; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,r); rows.append(t)
L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(key).tail(1).copy(); L['y']=(L.actual>=L.thr).astype(int)
L=L.merge(yl,on=['gid','pid'],how='left'); L['ypr']=L.yds_line/L.line
d=L[L.ypr.notna()].copy(); print('floors',len(L),'with yards line',len(d))
d['lb']=pd.qcut(d.line.rank(method='first'),3,labels=['lineLo','lineMid','lineHi'])
d['t']=d.groupby(['season','lb'],observed=True).ypr.transform(lambda s: pd.qcut(s.rank(method='first'),3,labels=['T1low','T2','T3high']))
last=d.season.max()
print('== receptions floors p 0.80-0.95 by yards-per-catch tercile (yds line / rec line) within season x rec-line tercile; gap = hit - p (pp)')
for per,x in [('early',d[d.season<last]),(f'{last}',d[d.season==last]),('all',d)]:
    s=[]
    for t in ['T1low','T2','T3high']:
        z=x[x.t==t]; a=cl(z,z.y-z.pm); s.append(f'{t} n={len(z)} ypr={z.ypr.mean():.1f} p={z.pm.mean():.3f} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
    print(f'  {per:5s}',' | '.join(s))
print('-- by rec-line tercile, all seasons (T1 vs T3)')
for b in ['lineLo','lineMid','lineHi']:
    s=[]
    for t in ['T1low','T3high']:
        z=d[(d.lb==b)&(d.t==t)]; a=cl(z,z.y-z.pm); s.append(f'{t} n={len(z)} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
    print(f'  {b:7s} mean line {d[d.lb==b].line.mean():.2f}',' | '.join(s))
d['ym']=(d.actual>d.line).astype(int)
print('-- main receptions over gap by ypr tercile:', {t:f"n={len(z)} {100*cl(z,z.ym-z.p)[0]:+.2f} se {100*cl(z,z.ym-z.p)[1]:.2f}" for t,z in d.groupby('t',observed=True)})
