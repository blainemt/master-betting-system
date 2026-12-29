"""Exploratory read-only diagnostic (Web Research Scout, 2026-12-02 ~11:30 PM PT). NOT preregistered, NOT proof.
Reads data/cbb/oos_predictions.parquet (frozen 2025, 2026 folds), features.parquet + production_calibration.json (2027 to date),
closing_lines.parquet. Compares our CBB margin model with the closing spread. Regular games only (min_games >= 5)."""
import pandas as pd, numpy as np, json
from scipy.stats import norm
B='data/cbb/'
def ll(p,y): p=np.clip(p,1e-6,1-1e-6); return -(y*np.log(p)+(1-y)*np.log(1-p)).mean()
def rel(name,p,y,edges=((.8,.85),(.85,.9),(.9,.95),(.95,1.01))):
    pf=np.where(p>=.5,p,1-p); win=np.where(p>=.5,y,1-y)
    for lo,hi in edges:
        k=(pf>=lo)&(pf<hi); print(f'  {name} P_fav [{lo},{hi}) n={k.sum()} pred={pf[k].mean():.3f} obs={win[k].mean():.3f}')
def ols(X,y):
    X=np.column_stack([np.ones(len(X)),X]); b=np.linalg.lstsq(X,y,rcond=None)[0]; r=y-X@b
    se=np.sqrt(np.diag(np.linalg.inv(X.T@X))*r.var()); return b,se
d=pd.read_parquet(B+'oos_predictions.parquet')
d=d[d.final & d.margin.notna() & d.home_spread.notna() & (d.min_games>=5)].copy(); d['cm']=-d.home_spread
y=(d.margin>0).astype(float).to_numpy(); SD=(d.margin-d.cm).std()
print('2025+2026 folds N',len(d),'close resid sd %.3f model resid sd %.3f'%(SD,(d.margin-d.mean_margin).std()))
for s,g in d.groupby('season'):
    b,se=ols(g[['mean_margin','cm']].to_numpy(),g.margin.to_numpy()); print(' season',s,len(g),'b_model %.3f (se %.3f) b_close %.3f (se %.3f)'%(b[1],se[1],b[2],se[2]))
b,se=ols(d[['mean_margin','cm']].to_numpy(),d.margin.to_numpy()); print(' all b_model %.3f (se %.3f) b_close %.3f (se %.3f)'%(b[1],se[1],b[2],se[2]))
b,se=ols(d[['mean_margin']].to_numpy(),d.margin.to_numpy()); print(' model-only slope %.3f'%b[1])
pc=norm.cdf((d.cm/SD).to_numpy()); pm=d.p_home_win.to_numpy()
print(' logloss model %.4f close-normal %.4f'%(ll(pm,y),ll(pc,y)))
rel('model',pm,y); rel('close-normal',pc,y)
d['cbin']=pd.cut(d.cm.abs(),[0,3,6,9,12,15,20,40]); d['cres']=d.margin-d.cm
print(' close-line residual sd by |close| bin:'); print(d.groupby('cbin',observed=True).cres.agg(['count','std']).round(2).to_string())
cal=json.load(open(B+'production_calibration.json'))['targets']['margin']
f=pd.read_parquet(B+'features.parquet'); c=pd.read_parquet(B+'closing_lines.parquet')[['game_id','home_spread']]
x=f[(f.season==2027)&f.final&f.margin.notna()].merge(c,on='game_id'); x=x[x.home_spread.notna()&(x.min_games>=5)].copy()
x['mm']=cal['intercept']+cal['slope']*x.raw_margin; x['cm']=-x.home_spread
sd=np.where(x.min_games<5,cal['residual_groups']['early']['sd'],cal['residual_groups']['regular']['sd'])
y2=(x.margin>0).astype(float).to_numpy(); pm2=norm.cdf((x.mm/sd).to_numpy()); pc2=norm.cdf((x.cm/SD).to_numpy())
b,se=ols(x[['mm','cm']].to_numpy(),x.margin.to_numpy())
print('2026-27 to date N',len(x),'b_model %.3f (se %.3f) b_close %.3f (se %.3f)'%(b[1],se[1],b[2],se[2]),'logloss model %.4f close %.4f'%(ll(pm2,y2),ll(pc2,y2)))
rel('model',pm2,y2,((.8,.85),(.85,.9),(.9,1.01),(.8,1.01))); rel('close-normal',pc2,y2,((.8,.85),(.85,.9),(.9,1.01),(.8,1.01)))
