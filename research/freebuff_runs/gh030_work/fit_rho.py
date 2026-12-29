import os,time,math
import numpy as np, pandas as pd
from scipy.special import ndtr, ndtri
from numpy.polynomial.legendre import leggauss
from numpy.polynomial.hermite import hermgauss
T0=time.time()
def log(*a): print(f'[{time.time()-T0:6.1f}s]',*a,flush=True)
W='research/freebuff_runs/gh030_work'
hist=pd.read_parquet(os.path.join(W,'sets_hist.parquet'))
f3=pd.read_parquet(os.path.join(W,'sets_f3.parquet'))
for d in [hist,f3]:
    d['era']=np.where(d['season']=='2025-26','oos_hist',np.where(d['season']=='2026-27-F3','f3','train'))
sets=pd.concat([hist,f3],ignore_index=True)
for c in ['family','sport','corr_regime','price_band','season','era','date','gid0','side_pattern','cluster']:
    if c in sets.columns: sets[c]=sets[c].astype('category')
log('sets',len(sets),'hist',len(hist),'f3',len(f3))
# drop nested from core fit
core=sets[sets.family!='nested_lines'].copy()
# GL nodes on [0,1] for pair joint
GLX,GLW=leggauss(12); GLX=(GLX+1)/2; GLW=GLW/2
def pair_joint_avg(p, rho, sub=None):
    # p Nx3; return avg over sets of (P12+P13+P23)/3 using GL over u1 in [0,p1]
    if sub is not None:
        p=p[sub]
    # do all 3 pairs by rotating columns
    out=[]
    b=math.sqrt(max(1-rho*rho,1e-12))
    for i,j in [(0,1),(0,2),(1,2)]:
        p1=p[:,i]; p2=p[:,j]
        q2=ndtri(np.clip(p2,1e-6,1-1e-6))
        u=p1[:,None]*GLX[None,:]  # NxK
        z1=ndtri(np.clip(u,1e-9,1-1e-9))
        qcond=(q2[:,None]-rho*z1)/b
        val=p1*np.sum(ndtr(qcond)*GLW[None,:],axis=1)
        out.append(val.mean())
    return np.mean(out), out
def fit_cell(df):
    p=df[['p1','p2','p3']].to_numpy(float); y=df[['y1','y2','y3']].to_numpy(float)
    n=len(p)
    if n<50: return None
    if n>4000:
        idx=np.linspace(0,n-1,4000).astype(int); ps=p[idx]; ys=y[idx]
    else: ps=p; ys=y
    emp_pairs=np.mean([np.mean(ys[:,i]*ys[:,j]) for i,j in [(0,1),(0,2),(1,2)]])
    grid=np.round(np.arange(-0.45,0.901,0.05),2)
    best=None
    for rho in grid:
        mod,_=pair_joint_avg(ps,float(rho))
        err=(mod-emp_pairs)**2
        if best is None or err<best[0]: best=(err,rho,mod)
    # evaluate train full pair avg at best
    mod_full,_=pair_joint_avg(p,float(best[1]))
    return {'n_train':n,'emp_pair':emp_pairs,'rho':float(best[1]),'mod_pair_train':mod_full,'rmse':math.sqrt(max(best[0],0))}
train=core[core.era=='train']
oos=core[core.era=='oos_hist']; f3c=core[core.era=='f3']
keys=['family','sport','corr_regime','price_band']
rows=[]
for key,g in train.groupby(keys,observed=True):
    r=fit_cell(g)
    if r is None: continue
    r.update(dict(zip(keys,key))); rows.append(r)
rho_df=pd.DataFrame(rows)
log('fitted cells',len(rho_df))
print(rho_df.sort_values(['family','corr_regime','price_band']).to_string(index=False,float_format=lambda x:f'{x:.3f}'))
# merge rho back and evaluate empirical/model all3 on OOS and F3 for matching cells; also fill default rho?
core=core.merge(rho_df[keys+['rho','n_train']],on=keys,how='left')
print('\nunmatched rows (no train rho):',core[core.rho.isna()].groupby(['era','family','sport','corr_regime'],observed=True).size().to_string())
# set rho=0 for indep if missing
core['rho']=core['rho'].fillna(0.0)
# For all3 model: positive rho use 1D GH, negative use 2D Cholesky quadrature; compute average all3 per cell/era
GHX,GHW=hermgauss(12); GHX=math.sqrt(2)*GHX; GHW=GHW/math.sqrt(math.pi)
def all3_gauss(p,rho):
    if abs(rho)<1e-6: return np.prod(p,1)
    if rho>0:
        q=ndtri(np.clip(p,1e-6,1-1e-6)); a=math.sqrt(rho); b=math.sqrt(max(1-rho,1e-12))
        cond=ndtr((q[:,None,:]-a*GHX[None,:,None])/b) # N,nodes,3
        return (np.prod(cond,axis=2)@GHW)
    # negative: 2D quadrature via Cholesky
    s=math.sqrt(1-rho*rho); c=rho*(1-rho)/s; d2=1-rho*rho-c*c
    if d2<=1e-9: return np.prod(p,1) # fallback
    d=math.sqrt(d2)
    q=ndtri(np.clip(p,1e-6,1-1e-6))
    n=len(p); out=np.zeros(n)
    z,w=hermgauss(8); z=math.sqrt(2)*z; w=w/math.sqrt(math.pi)
    for z1,w1 in zip(z,w):
        m1=z1
        for z2,w2 in zip(z,w):
            m2=rho*z1+s*z2
            m3=rho*z1+c*z2
            hit1=(m1<=q[:,0]).astype(float)
            hit2=(m2<=q[:,1]).astype(float)
            p3=ndtr((q[:,2]-m3)/d)
            out += w1*w2*hit1*hit2*p3
    return out
rows2=[]
for key,g in core.groupby(keys+['era'],observed=True):
    p=g[['p1','p2','p3']].to_numpy(float); y=g[['y1','y2','y3']].to_numpy(float)
    rho=float(g.rho.iloc[0])
    if len(g)>20000:
        idx=np.linspace(0,len(g)-1,20000).astype(int); ps=p[idx]; ys=y[idx]
    else: ps=p; ys=y
    m_all=all3_gauss(ps,rho).mean(); e_all=np.mean(np.prod(ys,1))
    rows2.append({**dict(zip(keys,key)),'era':g.era.iloc[0],'n':len(g),'rho':rho,'emp_all3':e_all,'mod_all3':m_all,'emp_indep':np.mean(np.prod(ps,1)),'mod_indep':np.mean(np.prod(ps,1))})
cal=pd.DataFrame(rows2)
print('\nCalibration OOS/F3 sample:')
sub=cal[(cal.n>=50)&(cal.era.isin(['oos_hist','f3']))].copy()
sub['lift_emp']=sub.emp_all3/sub.emp_indep
sub['lift_mod']=sub.mod_all3/sub.emp_indep
print(sub.sort_values(['family','corr_regime','price_band','era']).to_string(index=False,float_format=lambda x:f'{x:.3f}'))
rho_df.to_csv(os.path.join(W,'rho_fit.csv'),index=False)
cal.to_csv(os.path.join(W,'rho_calibration.csv'),index=False)
log('saved rho_fit.csv rho_calibration.csv')
