from pathlib import Path
import hashlib, json
import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control

P = Path(__file__).resolve().parent
source = P.parent / 'round_125/joined_forecasts.csv'
manifest = P.parent / 'round_125/forecast_rows.json'
cols = ['gid', 'season', 'date', 'reason', 'wind_mph', 'result']
x = pd.read_csv(source, usecols=cols)
assert set(x.season.unique()) <= {2021, 2022, 2023, 2024} and x.gid.is_unique
m = json.loads(manifest.read_text())
assert all(r['season'] in (2021, 2022, 2023, 2024) for r in m)
assert len(m) == len({r['gid'] for r in m})
assert set(x.gid) == {r['gid'] for r in m if r.get('reason') is None}
x['wind_mph'] = pd.to_numeric(x.wind_mph, errors='coerce')
x['eligible'] = x.reason.isna() & np.isfinite(x.wind_mph) & x.result.isin(['under', 'over'])
x['high'] = x.wind_mph >= 10
x['y'] = (x.result == 'under').astype(int)

def summary(years):
    records = [r for r in m if r['season'] in years]
    z = x[x.season.isin(years)]
    scored = z[z.eligible]
    return {'scheduled': len(records), 'forecast_matched': len(z),
            'forecast_unavailable': len(records)-len(z),
            'invalid_or_missing_forecast': int((~np.isfinite(z.wind_mph)).sum()),
            'pushes': int((z.result == 'push').sum()),
            'missing_or_other_result': int((~z.result.isin(['under','over','push'])).sum()),
            'eligible': len(scored), 'dates': int(scored.date.nunique()),
            'groups': {('high' if h else 'low'): {'n':len(g), 'unders':int(g.y.sum()), 'overs':int((1-g.y).sum())} for h,g in scored.groupby('high')}}
train = x[x.season.isin([2021, 2022]) & x.eligible].copy()
val = x[x.season.isin([2023, 2024]) & x.eligible].copy()
assert len(train) and len(val) and set(train.high.unique()) == {False, True}
base = (train.y.sum()+1)/(len(train)+2)
groups = {bool(h): (g.y.sum()+1)/(len(g)+2) for h,g in train.groupby('high')}
y = val.y.to_numpy(float)
p = val.high.map(groups).to_numpy(float)
q = np.full(len(val), base)
losses = {'brier': ((y-q)**2, (y-p)**2),
          'log_loss': (-(y*np.log(q)+(1-y)*np.log(1-q)), -(y*np.log(p)+(1-y)*np.log(1-p)))}
rng = np.random.default_rng(130)
dates = sorted(val.date.unique())
bidx = rng.integers(0, len(dates), size=(10000,len(dates)))
out = {'discovery':summary([2021,2022]), 'validation':summary([2023,2024]),
       'training_probabilities':{'constant':float(base), 'high':float(groups[True]), 'low':float(groups[False])},
       'validation_calibration': {'observed':float(y.mean()), 'constant_predicted':float(q.mean()), 'forecast_predicted':float(p.mean()),
          'groups': {('high' if h else 'low'): {'n':len(g), 'observed':float(g.y.mean()), 'forecast_predicted':float(groups[bool(h)])} for h,g in val.groupby('high')}},
       'bootstrap_replicates':10000, 'seed':130, 'tests_run':2,
       'input_sha256': {f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (source,manifest,P/'PREREG.md')}, 'metrics':{}}
pvals=[]
for name, (bl, fl) in losses.items():
    gain = bl-fl
    perdate = pd.DataFrame({'date':val.date.to_numpy(), 'gain':gain}).groupby('date').agg(total=('gain','sum'), n=('gain','size')).reindex(dates).to_numpy()
    draws = perdate[bidx].sum(axis=1)
    draws = draws[:,0]/draws[:,1]
    pv = min(1.,2*min((1+int((draws<=0).sum()))/10001,(1+int((draws>=0).sum()))/10001))
    pvals.append(pv)
    out['metrics'][name]={'baseline':float(bl.mean()),'forecast':float(fl.mean()),'gain':float(gain.mean()), 'ci95':[float(v) for v in np.quantile(draws,[.025,.975])], 'bootstrap_sign_p':pv}
for method in ['bh','by']:
    for name, v in zip(losses, false_discovery_control(pvals,method=method)):
        out['metrics'][name][method+'_q_m2']=float(v)
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
