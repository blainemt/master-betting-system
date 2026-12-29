"""Independent check of the saved replay's baseline, coverage and chronology."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import poisson
p=Path(__file__).resolve().parent
x=pd.read_csv(p.parent/'round_4'/'nhl_2021_2025_slice.csv.gz')
assert x.season.between(2021,2025).all()
r=json.loads((p/'nhl_shots_results.json').read_text())['rows']
checks=[]
for year in (2024,2025):
    tr=x[(x.season<year)&(x.side=='home')]
    freq=tr.groupby(['team','venue']).size().reset_index(name='n').sort_values(['team','n','venue'],ascending=[True,False,True]).drop_duplicates('team')
    venues=dict(zip(freq.team,freq.venue))
    away=x[(x.season==year)&(x.side=='away')].sort_values(['game_date','gid'])
    records=[]
    for row in away.itertuples(index=False):
        if venues.get(row.arena)!=row.venue: continue
        before=away[(away.team==row.team)&(away.game_date<row.game_date)]
        mu=(300+before.sog.sum())/(10+len(before))
        records.append((int(row.sog),float(mu),row.arena))
    for threshold in (30,35):
        ref=next(t for t in r if t['year']==year and t['threshold']==threshold)
        shots=np.array([a for a,b,c in records]); mu=np.array([b for a,b,c in records]); y=shots>=threshold
        q=np.clip(poisson.sf(threshold-1,mu),.005,.995)
        ll=float(np.mean(-(y*np.log(q)+(~y)*np.log1p(-q))))
        assert len(records)==ref['n'] and abs(ll-ref['baseline_ll'])<1e-12
        assert len(away)-len(records)==ref['excluded_target_games']
        checks.append({'year':year,'threshold':threshold,'n':len(records),'baseline_ll':ll,'matches_saved':True})
(p/'verification.json').write_text(json.dumps({'checks':checks,'scope':'Independently reconstructed coverage and strictly prior-date baseline; did not independently authenticate source data, rink factor or bootstrap.'},indent=2)+'\n')
print(json.dumps(checks))
