# POST-HOC descriptive extras (not preregistered, not counted in the keep rule): monthly mean model residual; shuffled-night placebo for M2_7
import json,numpy as np,pandas as pd
from scipy.stats import norm
D='research/model_continuous/mr51_cbb_rolling_night_residual_2026-12-10/'
d=pd.read_parquet('data/cbb/oos_predictions.parquet')
d['night']=d.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
d['a']=d.home_score+d.away_score;d['e']=d.a-d.mean_total;d['wt']=1/d.sd_total**2
d['mon']=d.night.str[:7]
out={'monthly_mean_e':{int(s):{m:[round(float(g.e.mean()),2),len(g)] for m,g in x.groupby('mon')} for s,x in d.groupby('season')}}
d=d.sort_values(['season','night','game_id']).reset_index(drop=True)
def feat(df,w=7,perm=None):
    x=np.zeros(len(df));h=np.zeros(len(df),bool)
    for s,g in df.groupby('season'):
        n=g.groupby('night').e.agg(['sum','count']).sort_index()
        order=list(n.index)
        if perm is not None: # shuffle which night's residuals sit in which calendar slot
            idx=perm.permutation(len(order));ns=n['sum'].values[idx];nc=n['count'].values[idx]
        else: ns=n['sum'].values;nc=n['count'].values
        cs=np.r_[0,np.cumsum(ns)];cc=np.r_[0,np.cumsum(nc)];v={};hh={}
        for i,nt in enumerate(order):
            lo=max(0,i-w);C=cc[i]-cc[lo]
            v[nt]=(cs[i]-cs[lo])/C if C>=30 else 0.0;hh[nt]=C>=30
        x[g.index]=g.night.map(v).values;h[g.index]=g.night.map(hh).values
    return x,h
def delta(x,h):
    tot=[]
    for s in (2025,2026):
        tr=d.season!=s;te=~tr
        xt=np.where(h[tr],x[tr],0.0);w=d.wt[tr].values;e=d.e[tr].values
        k=(w*xt*e).sum()/(w*xt*xt).sum()
        xe=np.where(h[te],x[te],0.0)
        mu0=d.mean_total[te].values;mu=mu0+k*xe;a=d.a[te].values;sd=d.sd_total[te].values
        tot.append(float((-norm.logpdf(a,mu0,sd)+norm.logpdf(a,mu,sd)).mean()))
    return tot
x,h=feat(d);real=delta(x,h)
rng=np.random.default_rng(20261210);null=[]
for i in range(200):
    # same permutation for both seasons drawn independently inside feat
    xx,hh=feat(d,perm=rng);null.append(delta(xx,hh))
null=np.array(null)
out['placebo_M2_7']={'real':real,'null_mean':null.mean(0).tolist(),'null_p95':np.percentile(null,95,axis=0).tolist(),'null_max':null.max(0).tolist(),'frac_null_ge_real':[float((null[:,j]>=real[j]).mean()) for j in (0,1)]}
json.dump(out,open(D+'extras_results.json','w'),indent=1);print(json.dumps(out,indent=1))
