#!/usr/bin/env python3
"""Independent arithmetic and aggregation checks; no new significance test."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import json
import numpy as np
import pandas as pd
p=Path(__file__).resolve().parent; rng=np.random.default_rng(133133); ncheck=0
for _ in range(5000):
 n=int(rng.integers(6,20));mins=rng.integers(1,50,n);s=float(mins.sum());t=float(np.sort(mins)[-5:].sum());c=59/60
 lo=t/(s+(n-5)*c);hi=(t+5*c)/(s+5*c)
 v=mins+rng.uniform(0,c,n);actual=np.sort(v)[-5:].sum()/v.sum()
 assert lo-1e-12<=actual<=hi+1e-12;ncheck+=1
x=pd.read_csv(p/'clock_slice.csv.gz',dtype={'gid':str});x=x[x.season.eq('2023-24')]
r=json.loads((p/'results.json').read_text());checks={}
for name,a,b in [('margin',x.margin.ge(20),x.margin.le(5)),('gap',x.gap.eq(0),x.gap.ge(3))]:
 delta=float(x.loc[a,'width'].mean()-x.loc[b,'width'].mean());expected=r['comparisons'][name]['validation']['difference'];assert abs(delta-expected)<1e-12;checks[name]=delta
# Post-hoc explanatory check of the dependency of width on number of recorded players.
source=p.parents[1]/'nba_sims/round_50/game_logs_2023-24.parquet'
d=pd.read_parquet(source,columns=['game_id','team','player_id']);d['team']=d.team.replace({'SAN':'SAS'});d.game_id=d.game_id.astype(str)
counts=d.groupby(['game_id','team']).player_id.size().rename('n_players').reset_index()
x=x.merge(counts,left_on=['gid','team'],right_on=['game_id','team'],validate='one_to_one')
mechanism={}
for name,a,b in [('margin',x.margin.ge(20),x.margin.le(5)),('gap',x.gap.eq(0),x.gap.ge(3))]:
 mechanism[name]={'group1_mean_listed_players':float(x.loc[a,'n_players'].mean()),'group0_mean_listed_players':float(x.loc[b,'n_players'].mean())}
out={'random_feasible_vector_checks':ncheck,'recomputed_validation_differences':checks,'posthoc_explanation_not_a_new_test':mechanism,'limits':'Does not establish source completeness, actual seconds, bootstrap validity or predictive value.'}
(p/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
