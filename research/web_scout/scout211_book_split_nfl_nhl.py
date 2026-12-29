# Scout 211: read-only. Does #208 (floors less overpriced when off-modal books sit ABOVE the modal line) replicate in NFL and NHL props?
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
from scipy.optimize import minimize_scalar
def sf(k,mu,r): return nbinom.sf(np.asarray(k)-1,r,r/(r+np.asarray(mu)))
def solve(line,p,r):
    k=np.floor(line)+1; lo=np.full(len(p),0.01); hi=np.full(len(p),400.0)
    for _ in range(70):
        m=(lo+hi)/2; up=sf(k,m,r)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def cl(x,e):
    gg=x.assign(e=e).groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1))
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
key=['gid','pid','market']
for sport in ['nfl','nhl']:
    Q=pd.read_pickle(f'data/engine/quotes_{sport}.pkl'); Q=Q[Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)].copy()
    mod=Q[Q.modal].groupby(key).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    rmap={}
    for mk in mod.market.unique():
        if sport=='nhl': rmap[mk]=P[f'nhl|PROP:{mk}|0:10']['dispersion']; continue
        tr=mod[(mod.market==mk)&(mod.season<=mod.season.min()+1)]
        def nll(lr):
            r=np.exp(lr); mu=solve(tr.line.values,tr.p.values,r); return -nbinom.logpmf(tr.actual.values.astype(int),r,r/(r+mu)).mean()
        rmap[mk]=float(np.exp(minimize_scalar(nll,bounds=(np.log(0.3),np.log(500)),method='bounded').x))
    print(f'\n######## {sport.upper()} NB r per market:', {k:round(v,2) for k,v in rmap.items()}, 'seasons', sorted(mod.season.unique()))
    mod['r']=mod.market.map(rmap); mod['mu']=solve(mod.line.values,mod.p.values,mod.r.values)
    Q=Q.merge(mod[key+['line']].rename(columns={'line':'mline'}),on=key); off=Q[~Q.modal]
    lo=off[off.line<off.mline].groupby(key).book.nunique().rename('n_lo'); hi=off[off.line>off.mline].groupby(key).book.nunique().rename('n_hi')
    d=mod.merge(lo,on=key,how='left').merge(hi,on=key,how='left').fillna({'n_lo':0,'n_hi':0})
    d['sk']=np.where((d.n_lo>0)&(d.n_hi==0),'off_below',np.where((d.n_hi>0)&(d.n_lo==0),'off_above',np.where(d.n_hi+d.n_lo>0,'both','none')))
    print('split classes', d.sk.value_counts().to_dict())
    step=1 if sport=='nhl' else None
    rows=[]
    for mk,g in d.groupby('market'):
        st=1.0 if (sport=='nhl' or mk=='player_receptions') else 5.0
        for o in range(0,25):
            t=g.copy(); t['thr']=np.floor(t.line)+1-o*st; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); rows.append(t)
    L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(key).tail(1).copy(); L['y']=(L.actual>=L.thr).astype(int)
    print('-- floors p 0.80-0.95: gap = hit - p (pp), game-clustered se')
    for per,x in [('early',L[L.season<L.season.max()]),('latest',L[L.season==L.season.max()]),('all',L)]:
        for sk in ['none','off_below','off_above','both']:
            z=x[x.sk==sk]
            if len(z)<80: continue
            a=cl(z,z.y-z.pm); print(f'  {per:6s} {sk:9s} n={len(z):6d} hit={z.y.mean():.4f} p={z.pm.mean():.4f} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
    print('-- by market, all seasons')
    for mk in sorted(L.market.unique()):
        s=[]
        for sk in ['none','off_below','off_above','both']:
            z=L[(L.market==mk)&(L.sk==sk)]
            if len(z)>=80: a=cl(z,z.y-z.pm); s.append(f'{sk} n={len(z)} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
        print(' ',mk,' | '.join(s))
    d['ym']=(d.actual>d.line).astype(int)
    print('-- main-line over gap by split (all seasons):', {sk:f"n={len(z)} {100*cl(z,z.ym-z.p)[0]:+.2f} se {100*cl(z,z.ym-z.p)[1]:.2f}" for sk,z in d.groupby('sk')})
