import os,json,gc,collections
from pathlib import Path
import numpy as np,pandas as pd,pyarrow as pa,pyarrow.parquet as pq
IN=Path(os.environ['AGENT37_INPUT_DIR']);OUT=Path(os.environ['AGENT37_OUTPUT_DIR']);OUT.mkdir(exist_ok=True,parents=True)
MAX='2026-12-26'
SPORT={'americanfootball_nfl':'NFL','basketball_nba':'NBA','icehockey_nhl':'NHL','basketball_ncaab':'NCAAB','americanfootball_ncaaf':'NCAAF','baseball_mlb':'MLB'}
CORE=set(SPORT.values())
COLS=['sport','snapshot_ts','commence_time','event_id','bookmaker','book_last_update','market','market_last_update']
root=next(p for p in IN.iterdir() if p.is_dir() and p.name.startswith('raw_'))
buf=[];errors=[];files=0;missing=collections.Counter();dropped=0
def ep(s):
 t=pd.to_datetime(pd.Series(s).reset_index(drop=True),utc=True,errors='coerce',format='mixed')
 return (t-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds().to_numpy(float)
def compact():
 global buf
 if not buf:return
 d=pd.concat(buf,ignore_index=True).drop_duplicates(['sport','event_id','t','bookmaker','market'])
 for c in ['sport','event_id','bookmaker','market','game_date']:d[c]=d[c].astype('category')
 buf=[d]
for p in sorted(root.rglob('*')):
 if not p.is_file():continue
 rel=str(p.relative_to(root))
 if p.name.endswith(('.db','.sqlite','-wal','-shm')):raise RuntimeError('protected file')
 try:
  d=None
  if rel.startswith('nfl_open_afl14/') and p.name.startswith(('open_','close_')) and p.suffix=='.json':
   x=json.load(open(p));d=pd.DataFrame(x.get('rows',[]))
  elif rel.startswith(('game_snapshots/','event_odds/')) and p.suffix=='.parquet':
   f=pq.ParquetFile(p);names=f.schema_arrow.names
   d=f.read(columns=[c for c in COLS if c in names]).to_pandas()
  elif rel.startswith('_probes/') and p.suffix=='.json':
   x=json.load(open(p))
   if isinstance(x,dict) and 'timestamp' in x:
    rows=[];data=x.get('data') or []
    if isinstance(data,dict):data=[data]
    for e in data:
     sp=SPORT.get(e.get('sport_key'))
     if not sp:continue
     for b in e.get('bookmakers',[]):
      for m in b.get('markets',[]):
       if m.get('key') in ['totals','spreads','h2h']:
        rows.append(dict(sport=sp,snapshot_ts=x['timestamp'],commence_time=e.get('commence_time'),event_id=e.get('id'),bookmaker=b.get('key'),book_last_update=b.get('last_update'),market=m['key'],market_last_update=m.get('last_update')))
    d=pd.DataFrame(rows)
  if d is None or not len(d):continue
  files+=1
  for c in COLS:
   if c not in d:d[c]=None;missing[c]+=1
  d=d[COLS]
  d=d[d.market.isin(['totals','spreads','h2h'])].copy()
  if not len(d):continue
  d['sport']=d.sport.astype(str).str.upper()
  d=d[d.sport.isin(CORE)].drop_duplicates(['sport','snapshot_ts','event_id','bookmaker','market'])
  if not len(d):continue
  d=d.reset_index(drop=True)
  d['t']=ep(d.snapshot_ts);start=ep(d.commence_time)
  d['book_u']=ep(d.book_last_update);d['market_u']=ep(d.market_last_update)
  d['game_date']=pd.to_datetime(start,unit='s',utc=True).tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')
  sd=pd.to_datetime(d.t,unit='s',utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
  bad=d.game_date.isna()|(d.game_date>MAX)|sd.isna()|(sd>MAX)
  dropped+=int(bad.sum())
  d=d[~bad&(d.t<start)].copy()
  d['market']=d.market.map({'totals':'Total','spreads':'Spread','h2h':'ML'})
  d=d[['sport','event_id','t','bookmaker','market','game_date','book_u','market_u']]
  for c in ['sport','event_id','bookmaker','market','game_date']:d[c]=d[c].astype(str)
  buf.append(d)
  if len(buf)>=200:compact();gc.collect()
 except Exception as e:
  errors.append(dict(path=rel,error=f'{type(e).__name__}: {e}'))
compact()
if buf:
 d=buf[0].copy()
 for c in ['sport','event_id','bookmaker','market','game_date']:d[c]=d[c].astype(str)
 assert (d.game_date<=MAX).all()
 d.to_parquet(OUT/'updates.parquet',index=False,compression='zstd')
else:d=pd.DataFrame(columns=['game_date'])
json.dump(dict(files=files,rows=len(d),errors=errors,missing_columns=dict(missing),dropped_cutoff=dropped,max_game_date=str(d.game_date.max()) if len(d) else None),open(OUT/'extract.json','w'),indent=2)
print('done',len(d),'errors',len(errors))
