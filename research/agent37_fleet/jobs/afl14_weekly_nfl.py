
import os,json
from pathlib import Path
import numpy as np,pandas as pd,pyarrow.parquet as pq
IN=Path(os.environ['AGENT37_INPUT_DIR']);OUT=Path(os.environ['AGENT37_OUTPUT_DIR']);OUT.mkdir(parents=True,exist_ok=True)
def find(n):return next(IN.rglob(n))
Q=pd.read_parquet(find('books.parquet'))
E=pd.read_parquet(find('events.parquet'))
E=E[E.sport=='NFL'].copy()
# Map events through all matched NFL rows.
M=Q[Q.sport=='NFL'][['event_id','gid','game_key','game_date','canonical_start']].drop_duplicates('event_id')
parts=[]
for p in sorted(IN.rglob('pairs_*.parquet')):
 d=pd.read_parquet(p,filters=[('sport','==','NFL')])
 if len(d):parts.append(d)
D=pd.concat(parts,ignore_index=True)
D=D[D.game_date.astype(str)<='2026-12-26'].drop(columns=['game_date','home_team','away_team'])
D=D.merge(M,on='event_id',how='inner')
D['lead']=(D.canonical_start-D.t)/3600
D=D[(D.t<D.canonical_start)&(D.lead>=6)&(D.lead<=192)].copy()
keys=['sport','gid','market']
op=D.groupby(keys,as_index=False).t.min()
O=D.merge(op,on=keys+['t'],how='inner');O['phase']='open'
nb=D.groupby(keys+['t'],as_index=False).bookmaker.nunique()
nb=nb[nb.bookmaker>=2].groupby(keys,as_index=False).t.min()
U=D.merge(nb,on=keys+['t'],how='inner');U['phase']='open_multi'
N=pd.concat([O,U],ignore_index=True)
N['p1']=N.p1.astype(float);N['p2']=N.p2.astype(float);N['fair']=N.p1/(N.p1+N.p2)
N['_bal']=(N.fair-.5).abs()
N=N.sort_values(keys+['phase','bookmaker','_bal','line']).drop_duplicates(keys+['phase','bookmaker'])
N=N[Q.columns]
# Preserve earliest lookahead quotes separately for sensitivity analysis.
L=Q[(Q.sport=='NFL')&(Q.phase=='open')].copy();L['phase']='open_earliest'
R=Q[~((Q.sport=='NFL')&Q.phase.isin(['open','open_multi']))]
R=pd.concat([R,N,L],ignore_index=True)
assert (R.game_date.astype(str)>='2026-12-27').sum()==0
assert (R.t>=R.canonical_start).sum()==0
R.to_parquet(OUT/'books.parquet',index=False,compression='zstd')
print(N.groupby(['phase','market']).gid.nunique())
print('saved',len(R))
