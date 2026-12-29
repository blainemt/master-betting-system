# Scout 220: read-only. Does the #219 model-free ratio map beat the NB on COUNT floors? NHL SOG (NB r=23.42 artifact) and NFL receptions (NB r=17.02).
# Map: empirical survival of actual/main-line per line bucket, fit on earlier seasons, scored on the last season. Floors p 0.80-0.95, one per player-game-market. Compare with NB on the same rows.
import pandas as pd, numpy as np
from scipy.stats import nbinom
def nbsf(k,mu,r): return nbinom.sf(np.asarray(k)-1,r,r/(r+np.asarray(mu)))
def solve_nb(line,p,r):
    k=np.floor(line)+1; lo=np.full(len(p),0.001); hi=np.full(len(p),40.0)
    for _ in range(60):
        m=(lo+hi)/2; up=nbsf(k,m,r)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def cl(x,e):
    gg=x.assign(e=e).groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1))
key=['gid','pid','market']
for f,mk,R in [('data/engine/quotes_nhl.pkl',None,23.42),('data/engine/quotes_nfl.pkl','player_receptions',17.02)]:
    Q=pd.read_pickle(f); Q=Q[Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)&Q.modal].copy()
    if mk is None:
        ms=Q.market.value_counts(); print('nhl markets',dict(ms.head(6))); mk=[m for m in ms.index if 'shot' in m.lower() or 'sog' in m.lower()][0]
    mod=Q[Q.market==mk].groupby(key).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    seas=sorted(mod.season.unique()); last=seas[-1]; tr=mod[mod.season<last].copy(); te=mod[mod.season==last].copy()
    print('=====',f.split('/')[-1],mk,'seasons',seas,'train',len(tr),'test',len(te),'lines',dict(mod.line.value_counts().head(5)))
    # count markets: lines are x.5; bucket by line value directly (few distinct), ECDF of actual within (line) bucket, plus logit p-shift
    from scipy.special import logit, expit
    E={l:np.sort(g.actual.values) for l,g in tr.groupby('line') if len(g)>=150}
    te=te[te.line.isin(E)].copy(); trs=tr[tr.line.isin(E)].copy()
    def S(l,k): a=E[l]; return 1-np.searchsorted(a,k,side='left')/len(a)
    for per,x in [('in-sample',trs),('holdout '+str(last),te)]:
        x=x.copy(); x['mu']=solve_nb(x.line.values,x.p.values,np.full(len(x),R)); out=[]
        for k in range(1,int(x.line.max())+1):
            t=x[np.floor(x.line)+1>k].copy(); t['thr']=k
            if not len(t): continue
            sk=np.clip([S(l,k) for l in t.line],1e-4,1-1e-4); sm=np.clip([S(l,int(np.floor(l))+1) for l in t.line],1e-4,1-1e-4)
            t['p_emp']=sk; t['p_shift']=expit(logit(sk)+logit(t.p)-logit(sm)); t['p_nb']=nbsf(k,t.mu.values,R); out.append(t)
        T=pd.concat(out)
        for col in ['p_nb','p_emp','p_shift']:
            L=T[(T[col]>=0.80)&(T[col]<0.95)].sort_values('thr').groupby(key).tail(1).copy(); L['y']=(L.actual>=L.thr).astype(int)
            a=cl(L,L.y-L[col]); s=f'  {per:14s} {col:7s} n={len(L)} p={L[col].mean():.4f} hit={L.y.mean():.4f} gap={100*a[0]:+.2f} se={100*a[1]:.2f}'
            for lo,hi in [(0.80,0.85),(0.85,0.90),(0.90,0.95)]:
                z=L[(L[col]>=lo)&(L[col]<hi)]
                if len(z)>=40: b=cl(z,z.y-z[col]); s+=f' | [{lo},{hi}) n={len(z)} {100*b[0]:+.2f}({100*b[1]:.2f})'
            print(s)
