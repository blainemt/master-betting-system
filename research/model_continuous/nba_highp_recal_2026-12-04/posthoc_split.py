"""POST HOC (labelled; not in PREREG): points vs non-points separate FLAT/RECAL fits; 2025 OOS (fit 2023-24) and 2026-27 (b) (fit 2023-25). Own stream."""
import os, sys, json, numpy as np, pandas as pd
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from scipy.optimize import minimize
rng=np.random.default_rng(20261203); B=2000; LOG=[]
def pr(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); LOG.append(s)
def lg(p): p=np.clip(p,1e-6,1-1e-6); return np.log(p/(1-p))
def ll(p,y): p=np.clip(p,1e-6,1-1e-6); return -(y*np.log(p)+(1-y)*np.log(1-p))
def fitR(p,y):
    z=lg(p); f=lambda w: np.mean(np.logaddexp(0,w[0]+w[1]*z)-y*(w[0]+w[1]*z)); return minimize(f,[0,1],method='BFGS').x
def boot(g,d):
    df=pd.DataFrame({'d':d,'c':1.0,'g':g}).groupby('g').sum(); A=df.values; n=len(A); idx=rng.integers(n,size=(B,n)); T=A[idx].sum(1); v=T[:,0]/T[:,1]
    return A[:,0].sum()/A[:,1].sum(),*np.percentile(v,[2.5,97.5])
H=pd.read_pickle(f'{D}/hist_legs.pkl'); H=H[H.p_tc>=.75].copy(); H['gid']=H.gid.astype(str)
S=pd.read_pickle(f'{D}/legs26.pkl'); S['hitv']=(S.y_val>=S.thr).astype(float); S=S[S.astat=='ok'].copy(); S['y']=S.hitv; S=S[S.p_tc>=.75].copy(); S['gid']=S.gid.astype(str)
FP=json.load(open(f'{D}/fit_params.json'))
for grp,sel in [('points',lambda d:d.market=='player_points'),('non-points (reb/ast/3pm)',lambda d:d.market!='player_points')]:
    for tag,tr_s,te_df,trname in [('2025 OOS (fit 2023-24)',[2023,2024],H[H.season==2025],'h'),('2026-27 (b) (fit 2023-25)',[2023,2024,2025],S,'s')]:
        tr=H[H.season.isin(tr_s)]; tr=tr[sel(tr)]; te=te_df[sel(te_df)]
        a,b=fitR(tr.p_tc.values,tr.y.values.astype(float)); dl=float((tr.y-tr.p_tc).mean())
        p=te.p_tc.values; y=te.y.values.astype(float); g=te.gid.values
        pR=np.where(p>=.75,1/(1+np.exp(-(a+b*lg(p)))),p); pF=np.clip(p+dl,1e-4,1-1e-4)
        pr(f'\n## {grp} | {tag}: fit a={a:+.3f} b={b:.3f} flat={dl*100:+.2f}pp | test n={len(te)} games={te.gid.nunique()}')
        for nm,pa in [('TC',p),('FLAT',pF),('RECAL',pR)]:
            m=pa>=.8; gp=boot(g[m],y[m]-pa[m]); pr(f'   {nm:5s} own p>=.80: n={int(m.sum())} gap={gp[0]*100:+.2f}pp [{gp[1]*100:+.2f},{gp[2]*100:+.2f}]  all-U gap={((y-pa).mean())*100:+.2f}')
        for nm,x,z in [('R-TC',pR,p),('F-TC',pF,p),('R-F',pR,pF)]:
            r=boot(g,ll(x,y)-ll(z,y)); pr(f'   dLL {nm} {r[0]*1e4:+.2f}e-4 [{r[1]*1e4:+.2f},{r[2]*1e4:+.2f}]')
# points role/star gap at p>=.80 (TC), 2025 and 2026-27 (b)
for tag,df in [('2025',H[H.season==2025]),('2026-27 (b)',S)]:
    d=df[(df.market=='player_points')&(df.p_tc>=.8)].copy(); d['grp']=np.where(d.line<15,'role','star')
    for gname,x in d.groupby('grp'):
        gp=boot(x.gid.values,(x.y-x.p_tc).values); pr(f'points p>=.80 TC gap {tag} {gname}: n={len(x)} games={x.gid.nunique()} {gp[0]*100:+.2f}pp [{gp[1]*100:+.2f},{gp[2]*100:+.2f}]')
open(f'{D}/results_posthoc_split.txt','w').write('\n'.join(LOG))
