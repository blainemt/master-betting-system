"""R1479 registered retrospective score. Inputs are read-only; results are local."""
import csv, hashlib, importlib.util, json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
D=Path(__file__).resolve().parent
OLD=D.parent/'round_1476'
spec=importlib.util.spec_from_file_location('features',OLD/'features.py')
feat=importlib.util.module_from_spec(spec);spec.loader.exec_module(feat)
source=OLD/'games_2005_2008.csv'
# Never pass later, closed evaluation-season outcomes to feature construction.
with source.open(newline='') as f:
    data=[r for r in csv.DictReader(f) if r['date'] <= '2007-04-18']
df=pd.DataFrame(data)
for col in ['season','neutral','home_pts','away_pts']:df[col]=pd.to_numeric(df[col])
df[['home','away']]=df[['home','away']].replace({'NJN':'BRK'})
rows=feat.make_features(df)
x=np.array([r['x'] for r in rows]); y=np.array([r['y'] for r in rows]); dates=np.array([r['date'] for r in rows]); predictions=[]
for date in sorted(set(dates)):
    if not '2006-10-31' <= date <= '2007-04-18':continue
    train=np.flatnonzero(dates<date); test=np.flatnonzero(dates==date)
    if len(train)<500:continue
    assert all(dates[train]<date) and all(dates[test]==date)
    model=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,solver='lbfgs'))
    model.fit(x[train],y[train]); prob=model.predict_proba(x[test])[:,1]
    predictions.extend({**{k:v for k,v in rows[i].items() if k!='x'},'model':float(p)} for i,p in zip(test,prob))
p=pd.DataFrame(predictions); assert p.gid.is_unique and len(p)>0
Y=p.y.to_numpy(); ml=feat.loss(Y,p.model); el=feat.loss(Y,p.elo); rng=np.random.default_rng(1479)
raw=[]; comparisons={}
for i,name in enumerate(['log_loss','brier']):
    d=ml[i]-el[i]; n=len(d); mean=float(d.mean()); sims=np.empty(10000)
    for k in range(10000):sims[k]=d[rng.integers(n,size=n)].mean()
    raw.append(float((1+np.sum(np.abs(sims-mean)>=abs(mean)))/10001))
    comparisons['model_minus_elo_'+name]={'model':float(ml[i].mean()),'comparator':float(el[i].mean()),'difference':mean,'simultaneous_95_ci':np.quantile(sims,[.00625,.99375]).tolist()}
raw += [1.,1.]
for v,ap in zip(comparisons.values(),feat.base.holm(raw)):v['holm_p']=ap
for name in ['log_loss','brier']:comparisons['model_minus_market_'+name]={'available':False,'holm_p':None}
q=np.r_[p.model,1-p.model]; outcome=np.r_[Y,1-Y];cal={}
for low,high in [(.7,.8),(.8,.9)]:
    m=(q>=low)&(q<high);cal[f'{low}-{high}']={'n':int(m.sum()),'mean_p':float(q[m].mean()) if m.any() else None,'hits':int(outcome[m].sum())}
result={'scope':'2006-07 exposed historical, first look','n_games':len(p),'date_min':str(p.date.min()),'date_max':str(p.date.max()),'n_market_matches':0,'market_unavailable_reason':'registered archive begins 2007-08; odds_hist.db lacks NBA game moneylines','comparisons':comparisons,'calibration':cal,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'bootstrap_games':10000,'seed':1479,'injuries':'authenticated pre-tip injuries unavailable','kalshi_ask_roi':'unavailable'}
(D/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
