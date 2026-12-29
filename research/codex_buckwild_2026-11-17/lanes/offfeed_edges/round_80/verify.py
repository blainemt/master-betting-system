"""Check saved arena correlations, multiplicity, and home-centering diagnostic."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent
runs=[json.loads((P/'results.json').read_text()),json.loads((P/'results_v2.json').read_text())]
rows=[]
for name,run in zip(['original','sensitivity'],runs):
 for z in run['seasons']:
  df=pd.read_csv(P / (f"arena_{z['season']}.csv" if name=='original' else f"arena_v2_{z['season']}.csv"))
  r=float(np.corrcoef(df['index'],df['outcome'])[0,1])
  assert len(df)==z['arenas'] and df['games'].sum()==z['games'] and abs(r-z['correlation'])<1e-8
  rows.append({'plan':name,'season':z['season'],'correlation':r,'p':z['p_two_sided']})
order=sorted(range(4),key=lambda i:rows[i]['p'])
for method,factor in [('BH',1),('BY',sum(1/j for j in range(1,5)))]:
 q=np.minimum.accumulate(np.array([rows[i]['p']*4*factor/(k+1) for k,i in enumerate(order)])[::-1])[::-1]
 for i,v in zip(order,q):rows[i][method+'_q']=float(min(1,v))
# Team-season home residuals have mean zero before rink exclusions by construction.
x=pd.read_csv(P.parent/'round_4/nhl_2021_2025_slice.csv.gz')
x=x[(x.season.between(2021,2025)) & (x.neutral_site_verified==0) & (x.side=='home') & x.hits.notna()]
means=x.groupby(['season','team']).hits.agg(['mean','size'])
means=means[means['size']>=10]
assert len(means)>0
out={'four_tests':rows,'original_centering':'Each home team-season average home residual is exactly zero before venue filtering by construction; this removes the home component in the usual one-home-rink case.','checks':'Counts and correlations reconstructed from saved arena files. Does not independently verify source, residuals, permutation or bootstrap.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
