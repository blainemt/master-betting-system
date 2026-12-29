from pathlib import Path
import hashlib, json
import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control

P=Path(__file__).resolve().parent
source=P.parent/'round_125/joined_forecasts.csv'
manifest=P.parent/'round_125/forecast_rows.json'
cols=['gid','season','date','home','reason','wind_mph','wind']
x=pd.read_csv(source,usecols=cols)
x=x[x.season.isin([2021,2022,2023,2024])].copy()
assert x.gid.is_unique
assert set(x.home.unique()) <= {'CHI','KC','BUF','NE'}
for col in ['wind_mph','wind']:
    x[col]=pd.to_numeric(x[col],errors='coerce')
m=json.loads(manifest.read_text())
assert len(m)==len({str(r['gid']) for r in m})
expected={str(r['gid']) for r in m if r['season'] in [2021,2022,2023,2024] and r.get('reason') is None}
assert set(x.gid.astype(str))==expected
x['eligible']=x.reason.isna() & np.isfinite(x.wind_mph) & np.isfinite(x.wind)
x['forecast_high']=x.wind_mph>=10
x['observed_high']=x.wind>=10

def overview(years):
    allm=[r for r in m if r['season'] in years]
    d=x[x.season.isin(years)]
    d=d[d.eligible]
    groups={}
    for high in [False,True]:
        g=d[d.forecast_high==high]
        groups['high' if high else 'low']={'n':len(g),'observed_high':int(g.observed_high.sum()),'observed_low':int((~g.observed_high).sum())}
    return {'scheduled':len(allm),'forecast_matched':sum(r.get('reason') is None for r in allm),'forecast_missing':sum(r.get('reason') is not None for r in allm),'matched_missing_wind':int((~x[x.season.isin(years)].eligible).sum()),'eligible':len(d),'dates':int(d.date.nunique()),'groups':groups}
train=x[x.season.isin([2021,2022]) & x.eligible].copy()
val=x[x.season.isin([2023,2024]) & x.eligible].copy()
assert len(train) and len(val)
base=(train.observed_high.sum()+1)/(len(train)+2)
pgroup={str(bool(h)):float((z.observed_high.sum()+1)/(len(z)+2)) for h,z in train.groupby('forecast_high')}
assert set(pgroup)=={'True','False'}
y=val.observed_high.to_numpy(dtype=float)
p=val.forecast_high.map(lambda z:pgroup[str(bool(z))]).to_numpy()
q=np.full(len(val),base)
loss={'brier':((y-q)**2-(y-p)**2),'log_loss':(-(y*np.log(q)+(1-y)*np.log(1-q))) - (-(y*np.log(p)+(1-y)*np.log(1-p)))}
rng=np.random.default_rng(129)
dates=sorted(val.date.unique()); bidx=rng.integers(0,len(dates),size=(10000,len(dates)))
result={'discovery':overview([2021,2022]),'validation':overview([2023,2024]),'training_base_probability':float(base),'training_group_probability':pgroup,'dates':len(dates),'bootstrap_replicates':len(bidx),'tests_run':2,'metrics':{},'sources_sha256':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [source,manifest,P/'PREREG.md']}}
pvals=[]
for name,gain in loss.items():
    groups=pd.DataFrame({'date':val.date.to_numpy(),'gain':gain}).groupby('date').agg(total=('gain','sum'),n=('gain','size')).reindex(dates)
    a=groups.to_numpy(); sample=a[bidx].sum(axis=1); draws=sample[:,0]/sample[:,1]
    pv=min(1.,2*min((1+int((draws<=0).sum()))/10001,(1+int((draws>=0).sum()))/10001))
    pvals.append(pv)
    baseline_loss=float(np.mean((y-q)**2)) if name=='brier' else float(np.mean(-(y*np.log(q)+(1-y)*np.log(1-q))))
    result['metrics'][name]={'baseline_loss':baseline_loss,'forecast_loss':baseline_loss-float(np.mean(gain)),'gain':float(np.mean(gain)),'ci95':list(map(float,np.quantile(draws,[.025,.975]))),'bootstrap_sign_p':pv}
for method in ['bh','by']:
    for k,v in zip(loss.keys(),false_discovery_control(pvals,method=method)):
        result['metrics'][k][method+'_q_m2']=float(v)
(P/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
print(json.dumps(result,indent=2,allow_nan=False))
