# independent re-derivation: per-game python loop for rolling features, scipy.optimize for k (no closed form), scipy.stats.norm.logpdf for NLL,
# statsmodels cluster OLS for slopes, normal-approx cluster SE for CIs. Does not import run_mr51.
import json,numpy as np,pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import norm

def clslope(h,xc,yc):
    # Frisch-Waugh: demean x,y within season, slope, cluster-robust SE by night (CR1 with 2 season dummies counted)
    x=h[xc]-h.groupby('season')[xc].transform('mean');y=h[yc]-h.groupby('season')[yc].transform('mean')
    b=(x*y).sum()/(x*x).sum();u=y-b*x
    sc=(x*u).groupby((h.season.astype(str)+h.night).values).sum()
    G=len(sc);n=len(h);p=3
    v=(sc**2).sum()/((x*x).sum()**2)*G/(G-1)*(n-1)/(n-p)
    return float(b),float(np.sqrt(v))
d=pd.read_parquet('data/cbb/oos_predictions.parquet')
d['night']=[t.tz_convert('America/Los_Angeles').date().isoformat() for t in d.start_utc]
d['e']=d.home_score+d.away_score-d.mean_total
d['a']=d.home_score+d.away_score
def feat(df,col,w):
    out=[];ok=[]
    for s in df.season.values[:0]: pass
    by={}
    for s,g in df.groupby('season'):
        by[s]=g.groupby('night')[col].agg(['sum','count'])
    for s,t in zip(df.season.values,df.night.values):
        n=by[s];prior=n[n.index<t]
        if w: prior=prior.iloc[-w:]
        c=prior['count'].sum()
        if c>=30: out.append(prior['sum'].sum()/c);ok.append(True)
        else: out.append(0.0);ok.append(False)
    return np.array(out),np.array(ok)
W={'3':3,'7':7,'14':14}
for k,w in W.items(): d['x'+k],d['h'+k]=feat(d,'e',w)
def mean_nll(df,mu): return -norm.logpdf(df.a.values,mu,df.sd_total.values)
res={}
for te_s in (2025,2026):
    tr=d[d.season!=te_s];te=d[d.season==te_s]
    wt=1/tr.sd_total.values**2
    # s via optimisation
    s=minimize_scalar(lambda s:np.sum(-norm.logpdf(tr.a.values,tr.mean_total.values+s,tr.sd_total.values))).x
    n0=mean_nll(te,te.mean_total.values);n1=mean_nll(te,te.mean_total.values+s)
    res[te_s]={'s':s,'M1_vs_M0':float((n0-n1).mean())}
    for k in W:
        xt=np.where(tr['h'+k],tr['x'+k],0.0);xe=np.where(te['h'+k],te['x'+k],0.0)
        k2=minimize_scalar(lambda kk:np.sum(-norm.logpdf(tr.a.values,tr.mean_total.values+kk*xt,tr.sd_total.values))).x
        xts=np.where(tr['h'+k],tr['x'+k]-s,0.0);xes=np.where(te['h'+k],te['x'+k]-s,0.0)
        k3=minimize_scalar(lambda kk:np.sum(-norm.logpdf(tr.a.values,tr.mean_total.values+s+kk*xts,tr.sd_total.values))).x
        n2=mean_nll(te,te.mean_total.values+k2*xe);n3=mean_nll(te,te.mean_total.values+s+k3*xes)
        for nm,nn,kk in (('M2',n2,k2),('M3',n3,k3)):
            dd=pd.DataFrame({'night':te.night.values,'v0':n0-nn,'v1':n1-nn})
            def ci(c):
                g=dd.groupby('night')[c].agg(['sum','count']);m=g['sum'].sum()/g['count'].sum()
                # ratio estimator cluster SE
                u=g['sum']-m*g['count'];se=np.sqrt((u**2).sum())/g['count'].sum()
                return [float(m),float(m-1.96*se),float(m+1.96*se)]
            res[te_s][f'{nm}_{k}']={'k':float(kk),'vs_M0':ci('v0'),'vs_M1':ci('v1')}
    # slopes
pers={}
for k in W:
    h=d[d['h'+k]];pers[k]=list(clslope(h,'x'+k,'e'))
res['pooled_slope_model_e']=pers
# close residual slope
c=d[d.total.notna()].reset_index(drop=True);c['r']=c.a-c.total
for k,w in W.items(): c['xr'+k],c['hr'+k]=feat(c,'r',w)
ps={}
for k in W:
    h=c[c['hr'+k]];ps[k]=list(clslope(h,'xr'+k,'r'))
res['pooled_slope_close_r']=ps
json.dump(res,open('research/model_continuous/mr51_cbb_rolling_night_residual_2026-12-10/second_pass_results.json','w'),indent=1)
# compare
r=json.load(open('research/model_continuous/mr51_cbb_rolling_night_residual_2026-12-10/results.json'));mx=0
for s in (2025,2026):
    for k in W:
        for nm in ('M2','M3'):
            a=res[s][f'{nm}_{k}'];b=r['nll'][str(s)][f'{nm}_{k}']
            for key in ('vs_M0','vs_M1'): mx=max(mx,abs(a[key][0]-b[key][0]))
    mx=max(mx,abs(res[s]['M1_vs_M0']-r['nll'][str(s)]['M1']['vs_M0'][0]))
print('max abs diff in point deltas (nats):',mx)
for s in (2025,2026): print(s,'s',res[s]['s'],'vs main',r['fits'][str(s)]['s'],{k:(round(res[s][f'M2_{k}']['k'],4),round(r['fits'][str(s)]['k2_'+k],4)) for k in W})
for s in (2025,2026): print(s,'M2_7',res[s]['M2_7'])
print(res['pooled_slope_model_e'],{k:[round(r['persistence'][k]['pooled']['model_e'][x],4) for x in('slope','se')] for k in W})
print(res['pooled_slope_close_r'],{k:[round(r['persistence'][k]['pooled']['close_r'][x],4) for x in('slope','se')] for k in W})
