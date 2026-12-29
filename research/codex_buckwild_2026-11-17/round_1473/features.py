"""Second registered look on older NBA winner sample; outputs only in this directory."""
import collections, importlib.util, json, math, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

D=Path(__file__).resolve().parent
ROOT=D.parents[2]
spec=importlib.util.spec_from_file_location('base',D/'base.py')
base=importlib.util.module_from_spec(spec); spec.loader.exec_module(base)

def make_features(df):
    rows=base.features(df)
    by_id={str(r['gid']):r for r in rows}
    elo=collections.defaultdict(lambda:1500.0)
    form=collections.defaultdict(lambda:collections.deque(maxlen=20))
    season=None
    for date,day in df.sort_values(['date','game_id']).groupby('date',sort=True):
        s=int(day.season.iloc[0])
        if season is not None and s!=season:
            for team in elo: elo[team]=1500+.75*(elo[team]-1500)
        season=s; changes=collections.defaultdict(float); updates=[]
        for g in day.itertuples():
            h,a=g.home,g.away; edge=0 if g.neutral else 65
            ep=float(expit(math.log(10)*(elo[h]-elo[a]+edge)/400))
            if not g.neutral:
                row=by_id[str(g.game_id)]
                assert np.isclose(row['elo'],ep,atol=1e-12)
                row['x'].append(sum(form[h])/(len(form[h])+5)-sum(form[a])/(len(form[a])+5))
            margin=float(g.home_pts-g.away_pts)
            updates.extend([(h,margin+(elo[a]-1500)/28-edge/28),(a,-margin+(elo[h]-1500)/28+edge/28)])
            d=20*(int(margin>0)-ep); changes[h]+=d;changes[a]-=d
        for t,d in changes.items():elo[t]+=d
        for t,value in updates:form[t].append(value)
    assert all(len(r['x'])==12 for r in rows)
    return rows

def loss(y,p):
    p=np.asarray(p);return -y*np.log(p)-(1-y)*np.log1p(-p),(p-y)**2

def boot(d,rng):
    n=len(d); observed=float(np.mean(d)); sims=np.empty(10000)
    for i in range(10000):sims[i]=np.mean(d[rng.integers(n,size=n)])
    p=float((1+np.sum(np.abs(sims-observed)>=abs(observed)))/10001)
    return observed,np.quantile(sims,[.0025,.9975]).tolist(),p

