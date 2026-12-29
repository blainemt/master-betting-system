import os,json,gc
from pathlib import Path
import numpy as np,pandas as pd,pyarrow.parquet as pq
IN=Path(os.environ['AGENT37_INPUT_DIR']);OUT=Path(os.environ['AGENT37_OUTPUT_DIR']);OUT.mkdir(parents=True,exist_ok=True)
MAX='2026-12-26'
SHARP=['pinnacle','circasports','circa','bookmaker','bookmakereu','betonlineag','lowvig']
SOFT=['draftkings','fanduel','betmgm','williamhill_us','caesars','fanatics','betrivers','espnbet','bovada']
BOOKS=set(SHARP+SOFT)
def rd(p,cols=None):
 d=pd.read_parquet(p,columns=cols)
 for c in d:
  if isinstance(d[c].dtype,pd.CategoricalDtype) or d[c].dtype==object:
   d[c]=d[c].astype(str)
 return d

ups=[]
for p in sorted(IN.rglob('updates_*.parquet')):
 d=rd(p)
 d=d[d.bookmaker.isin(BOOKS)].copy()
 assert (d.game_date<=MAX).all()
 # Prefer market-specific update; fall back to bookmaker update only if market update is missing.
 m=d.market_u.to_numpy(float);b=d.book_u.to_numpy(float);t=d.t.to_numpy(float)
 u=np.where(np.isfinite(m),m,b)
 # A market update recorded after the snapshot cannot be treated as known at that snapshot.
 u=np.where(np.isfinite(u)&(u<=t),u,np.nan)
 d['u']=u
 ups.append(d[['sport','event_id','t','bookmaker','market','game_date','u']])
U=pd.concat(ups,ignore_index=True);del ups
U['t']=U.t.astype(float)
U=U.sort_values('u',na_position='first').drop_duplicates(['sport','event_id','t','bookmaker','market'],keep='first')
for c in ['sport','event_id','bookmaker','market','game_date']:U[c]=U[c].astype('category')
gc.collect()

B=pd.read_parquet(next(IN.rglob('books.parquet')))
E=pd.read_parquet(next(IN.rglob('events.parquet')))
for c in ['sport','gid','game_key','game_date','event_id','market','phase','bookmaker','source']:B[c]=B[c].astype(str)
B=B[B.game_date<=MAX].copy()
O=B[B.phase=='open_multi'][['sport','gid','market','t']].drop_duplicates(['sport','gid','market']).rename(columns={'t':'open_t'})
C=B[B.phase=='close'][['sport','gid','market','t']].drop_duplicates(['sport','gid','market']).rename(columns={'t':'close_t'})
G=B[B.t.notna()].groupby(['sport','gid'],as_index=False).agg(canonical_start=('canonical_start','min'))
EM=E[['sport','event_id','gid','game_key','game_date']].drop_duplicates(['sport','event_id']).copy()
for c in EM:EM[c]=EM[c].astype(str)
# Include duplicate event mappings recorded in books.
EM2=B[['sport','event_id','gid','game_key','game_date']].drop_duplicates(['sport','event_id'])
EM=pd.concat([EM2,EM],ignore_index=True).drop_duplicates(['sport','event_id'])

parts=[]
for p in sorted(IN.rglob('pairs_*.parquet')):
 f=pq.ParquetFile(p)
 for batch in f.iter_batches(batch_size=250000,columns=['sport','event_id','t','bookmaker','market','line','game_date','start','p1','p2']):
  d=batch.to_pandas()
  for c in ['sport','event_id','bookmaker','market','game_date']:d[c]=d[c].astype(str)
  d=d[d.bookmaker.isin(BOOKS)&(d.game_date<=MAX)].copy()
  if not len(d):continue
  d=d.drop(columns=['game_date']).merge(EM,on=['sport','event_id'],how='inner')
  d=d.merge(O,on=['sport','gid','market'],how='inner')
  d['t']=d.t.astype(float)
  d=d[d.t>d.open_t].copy()
  if not len(d):continue
  d=d.merge(G,on=['sport','gid'],how='left')
  d['canonical_start']=np.fmin(d.canonical_start.fillna(np.inf),d.start.astype(float))
  d=d[d.t<d.canonical_start].copy()
  d=d.drop(columns=['open_t','start'])
  for c in ['sport','event_id','bookmaker','market','gid','game_key','game_date']:d[c]=d[c].astype('category')
  parts.append(d)
 gc.collect()
H=pd.concat(parts,ignore_index=True);del parts
for c in ['sport','event_id','bookmaker','market','gid','game_key','game_date']:H[c]=H[c].astype(str)
H['p1']=H.p1.astype(float);H['p2']=H.p2.astype(float)
H['fair']=H.p1/(H.p1+H.p2)
H['_bal']=(H.fair-.5).abs()
H=H.sort_values(['sport','gid','market','t','bookmaker','_bal','line']).drop_duplicates(['sport','gid','market','t','bookmaker'])
H=H.drop(columns='_bal')
for c in ['sport','event_id','bookmaker','market','game_date']:U[c]=U[c].astype(str)
H=H.merge(U.drop(columns='game_date'),on=['sport','event_id','t','bookmaker','market'],how='left')
H=H.merge(C,on=['sport','gid','market'],how='left')
H['before_close']=H.close_t.isna()|(H.t<H.close_t)

# Retain all snapshots needed for delayed execution, plus latest snapshots for Kalshi.
# Keep: first snapshot, first at/after 15, 30, 60 minutes before close; and closing/latest snapshots.
keys=['sport','gid','market']
H=H.merge(O,on=keys,how='left')
times=H[keys+['t','open_t','before_close']].drop_duplicates(keys+['t']).sort_values(keys+['t'])
pre=times[times.before_close]
chosen=[]
for name,delay in [('next',0),('15',900),('30',1800),('60',3600)]:
 z=pre[pre.t>=pre.open_t+delay].drop_duplicates(keys).copy()
 z['delay_type']=name
 chosen.append(z[keys+['t','delay_type']])
CH=pd.concat(chosen,ignore_index=True)
sel=CH[keys+['t']].drop_duplicates()
sel['delayed_selected']=True
H=H.merge(sel,on=keys+['t'],how='left')
H['delayed_selected']=H.delayed_selected.eq(True)

# For recent games, retain additional history for causal Kalshi steam analysis.
recent=H.game_date>='2026-08-01'
keep=H.delayed_selected|recent
# Limit recent history to sharp books plus selected delayed snapshots.
keep=H.delayed_selected|(recent&H.bookmaker.isin(SHARP))
H2=H[keep].copy()

# Opening updates only, compact.
BO=B[['sport','event_id','t','bookmaker','market']].drop_duplicates()
UO=BO.merge(U,on=['sport','event_id','t','bookmaker','market'],how='inner')

def save(d,n):
 d=d.copy()
 assert int((d.game_date.astype(str)>MAX).sum())==0
 for c in d:
  if d[c].dtype==object:d[c]=d[c].astype('category')
 d.to_parquet(OUT/n,index=False,compression='zstd')
 print(n,len(d),(OUT/n).stat().st_size,flush=True)
save(H2.drop(columns=['open_t']),'history.parquet')
save(UO,'updates.parquet')
json.dump(dict(history_rows_before_compaction=len(H),history_rows=len(H2),updates=len(UO),
 opening_rows=len(B),opening_update_matches=len(UO),max_game_date=str(H2.game_date.max()),
 rows_ge_2026_12_27=int((H2.game_date>='2026-12-27').sum())),open(OUT/'history_meta.json','w'),indent=2)
