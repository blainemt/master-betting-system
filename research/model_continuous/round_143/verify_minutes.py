#!/usr/bin/env python3
"""Independent streaming minutes history and replay metric verification."""
import collections,csv,gzip,json,math
from pathlib import Path
import pandas as pd
root=Path('research/model_continuous/round_143')
panel=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','date','min','pts','reb','ast','tpm']].dropna().copy()
panel=panel[panel['min']>0].sort_values(['date','gid','pid'])
history=collections.defaultdict(lambda:[0,0.]); priors={}
for day,group in panel.groupby('date',sort=True):
 for x in group.itertuples(index=False):
  key=(str(x.gid),str(x.pid)); assert key not in priors
  n,total=history[str(x.pid)]; priors[key]=(n,total/n if n else None,float(x.min))
 for x in group.itertuples(index=False):
  h=history[str(x.pid)]; h[0]+=1; h[1]+=float(x.min)
acc=collections.defaultdict(lambda: {'n':0,'hits':0,'brier':0.,'ll':0.,'minutes':0.,'prior':0.,'games':set(),'players':set()})
with gzip.open('research/model_continuous/round_125/live_clock_rows.csv.gz','rt') as f:
 for row in csv.DictReader(f):
  gid,pid=row['gid'],row['pid']; n,prior,minutes=priors[(gid,pid)]; assert n==int(row['prior_games']) and prior>0
  key='at_most_half' if minutes<=prior*.5 else 'over_half_to_1_5' if minutes<=prior*1.5 else 'over_1_5'
  y=int(row['y']); a=float(row['p_clock']); b=float(row['p_ignore'])
  bd=(a-y)**2-(b-y)**2; a=min(.999,max(.001,a)); b=min(.999,max(.001,b)); ld=(-math.log(a if y else 1-a))-(-math.log(b if y else 1-b))
  for name in ('all',key):
   x=acc[name]; x['n']+=1;x['hits']+=y;x['brier']+=bd;x['ll']+=ld;x['minutes']+=minutes;x['prior']+=prior;x['games'].add(gid);x['players'].add(pid)
expected=json.loads((root/'minutes_audit.json').read_text()); out={}
for key,x in acc.items():
 ref=expected['all'] if key=='all' else expected['groups'][key]; n=x['n']
 vals={'n':n,'hits':x['hits'],'games':len(x['games']),'players':len(x['players']),'mean_final_minutes':x['minutes']/n,'mean_prior_minutes':x['prior']/n,'brier_clock_minus_ignore':x['brier']/n,'ll_clock_minus_ignore':x['ll']/n}
 for k,v in vals.items(): assert abs(v-ref[k])<1e-9,(key,k,v,ref[k])
 out[key]=vals
(root/'minutes_verification.json').write_text(json.dumps({'method':'Independent per-player date-batch history and streaming score calculation; all groups matched.','groups':out},indent=2)+'\n')
print('All minutes histories, group counts, losses and weighted means match.')
