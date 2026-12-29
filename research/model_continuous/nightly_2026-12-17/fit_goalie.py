"""Walk-forward fit per prereg 365471d31 (H1,H2) and freeze on 2023-25. No 2026-27 or Kalshi data used."""
import json,subprocess,hashlib,numpy as np,pandas as pd
from scipy.stats import poisson
D=pd.read_csv('nhl/skater_rows.csv.gz');D['GQ']=D.GQ.fillna(0.)
H=D[D.season<=2025].copy()
def fit(d,cols):
    X=np.column_stack([np.ones(len(d))]+[d[c].to_numpy(float) for c in cols]);off=np.log(d.lam0.to_numpy());y=d.y.to_numpy(float);b=np.zeros(X.shape[1])
    for _ in range(50):
        mu=np.exp(off+X@b);g=X.T@(y-mu);Hs=(X*mu[:,None]).T@X;st=np.linalg.solve(Hs,g);b+=st
        if np.abs(st).max()<1e-10:break
    se=np.sqrt(np.diag(np.linalg.inv(Hs)));return b,se
def lp(d,b,cols):
    X=np.column_stack([np.ones(len(d))]+[d[c].to_numpy(float) for c in cols]);lam=d.lam0.to_numpy()*np.exp(X@b);return lam
def boot(d,col,seed=20261217):
    t=d.groupby('game')[col].agg(['sum','count']);s,n=t['sum'].to_numpy(),t['count'].to_numpy()
    i=np.random.default_rng(seed).integers(0,len(n),(10000,len(n)));bb=s[i].sum(1)/n[i].sum(1)
    p=min(1.,float((2*min((bb<=0).sum(),(bb>=0).sum())+1)/10001));return [float(s.sum()/n.sum()),np.quantile(bb,[.025,.975]).tolist(),p]
def bll(y,p):p=np.clip(p,1e-6,1-1e-6);return y*np.log(p)+(1-y)*np.log1p(-p)
C=['GQ','BK'];out={'folds':{}}
for name,tr,te in [('H1',[2023],2024),('H2',[2023,2024],2025)]:
    a=H[H.season.isin(tr)];t=H[H.season==te].copy()
    b0,_=fit(a,[]);b1,se=fit(a,C)
    l0=lp(t,b0,[]);l1=lp(t,b1,C);y=t.y.to_numpy()
    t['g_pois']=poisson.logpmf(y,l1)-poisson.logpmf(y,l0)
    for k in (1,2):
        p0=1-poisson.cdf(k-1,l0);p1=1-poisson.cdf(k-1,l1);yy=(y>=k).astype(float);t[f'g_{k}']=bll(yy,p1)-bll(yy,p0)
    out['folds'][name]=dict(train=tr,test=te,n_test=len(t),games=int(t.game.nunique()),coef=dict(zip(['a','GQ','BK'],b1.round(5).tolist())),se=dict(zip(['a','GQ','BK'],se.round(5).tolist())),
        pois_ll_gain=boot(t,'g_pois'),bin1_ll_gain=boot(t,'g_1'),bin2_ll_gain=boot(t,'g_2'))
    print(name,out['folds'][name])
# per-season coefficient stability
out['per_season']={int(s):dict(zip(['a','GQ','BK'],fit(H[H.season==s],C)[0].round(5).tolist())) for s in (2023,2024,2025)}
b,se=fit(H,C);bk=float(H.BK.mean())
fz=dict(fitted_at=subprocess.check_output(['date','-Is'],text=True).strip(),prereg='365471d31',fit_seasons=[2023,2024,2025],n=len(H),games=int(H.game.nunique()),coef=dict(zip(['a','GQ','BK'],b.tolist())),se=dict(zip(['a','GQ','BK'],se.tolist())),BK_mean_fit=bk,
  shift='f=exp(GQ_coef*GQ + BK_coef*(BK - BK_mean_fit)); intercept not applied',note='GQ missing (no starter flag in box) filled 0 (league average) — not specified in prereg; affects 0 rows 2023-25, 488 rows 2026-27',
  input_sha256=hashlib.sha256(open('nhl/skater_rows.csv.gz','rb').read()).hexdigest())
out['frozen']=fz;json.dump(fz,open('frozen_goalie.json','w'),indent=1);json.dump(out,open('goalie_wf.json','w'),indent=1)
print('per_season',out['per_season']);print('frozen',fz['coef'],fz['se'],bk)
