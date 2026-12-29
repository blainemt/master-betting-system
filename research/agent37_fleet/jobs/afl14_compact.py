
import os,sys,json,glob,time,gc,collections
from pathlib import Path
import numpy as np,pandas as pd,pyarrow as pa,pyarrow.parquet as pq

R=Path('/workspace/master-betting');F=R/'research/agent37_fleet'
B=R/'data/odds_api_historical';S=F/'jobs/afl14_stage'
MAX='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
SPORTKEY={'americanfootball_nfl':'NFL','basketball_nba':'NBA','icehockey_nhl':'NHL','basketball_ncaab':'NCAAB','americanfootball_ncaaf':'NCAAF','baseball_mlb':'MLB'}
COLS=['sport','snapshot_ts','commence_time','event_id','home_team','away_team','bookmaker','market','outcome','point','price']

def avail():
 for l in open('/proc/meminfo'):
  if l.startswith('MemAvailable:'):return int(l.split()[1])/1024/1024

def ep(s):
 t=pd.to_datetime(pd.Series(s).reset_index(drop=True),utc=True,errors='coerce',format='mixed')
 return (t-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds().to_numpy(float)

def pair(d):
 if d is None or len(d)==0:return pd.DataFrame(),0
 d=d.copy().reset_index(drop=True)
 d['sport']=d.sport.astype(str).str.upper()
 d=d[d.sport.isin(CORE)&d.market.isin(['totals','spreads','h2h'])].copy()
 if len(d)==0:return pd.DataFrame(),0
 d['t']=ep(d.snapshot_ts);d['start']=ep(d.commence_time)
 gd=pd.to_datetime(d.start,unit='s',utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
 sd=pd.to_datetime(d.t,unit='s',utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
 d['game_date']=gd.to_numpy()
 bad=(d.game_date.isna())|(d.game_date>MAX)|sd.isna().to_numpy()|(sd.to_numpy()>MAX)
 dropped=int(bad.sum())
 d=d[~bad&(d.t<d.start)].copy()
 if not len(d):return pd.DataFrame(),dropped
 o=pd.to_numeric(d.price,errors='coerce').to_numpy(float)
 d['imp']=np.where(o<=-100,-o/(-o+100),np.where(o>=100,100/(o+100),np.nan))
 d=d[np.isfinite(d.imp)&(d.imp>.005)&(d.imp<.995)].copy()
 if not len(d):return pd.DataFrame(),dropped
 first=np.where(d.market=='totals',d.outcome=='Over',d.outcome==d.home_team)
 second=np.where(d.market=='totals',d.outcome=='Under',d.outcome==d.away_team)
 pt=pd.to_numeric(d.point,errors='coerce').to_numpy(float)
 d['line']=np.where(d.market=='totals',pt,np.where(d.market=='spreads',np.where(first,pt,-pt),0.))
 d['market']=d.market.map({'totals':'Total','spreads':'Spread','h2h':'ML'})
 d=d[np.isfinite(d.line)]
 first=pd.Series(first,index=first.index) if isinstance(first,pd.Series) else first
 # Recompute masks after filtering.
 first=np.where(d.market=='Total',d.outcome=='Over',d.outcome==d.home_team)
 second=np.where(d.market=='Total',d.outcome=='Under',d.outcome==d.away_team)
 k=['sport','event_id','t','bookmaker','market','line']
 a=d.loc[first,k+['game_date','start','home_team','away_team','imp']].drop_duplicates(k).rename(columns={'imp':'p1'})
 b=d.loc[second,k+['imp']].drop_duplicates(k).rename(columns={'imp':'p2'})
 p=a.merge(b,on=k,how='inner')
 p=p[(p.p1+p.p2).between(.95,1.25)].copy()
 return p,dropped

def probe(p):
 x=json.load(open(p))
 if not isinstance(x,dict) or 'timestamp' not in x:return pd.DataFrame()
 data=x.get('data') or []
 if isinstance(data,dict):data=[data]
 rows=[]
 for e in data:
  sp=SPORTKEY.get(e.get('sport_key'))
  if not sp or 'bookmakers' not in e:continue
  for b in e.get('bookmakers',[]):
   for m in b.get('markets',[]):
    if m.get('key') not in ['totals','spreads','h2h']:continue
    for o in m.get('outcomes',[]):
     rows.append(dict(sport=sp,snapshot_ts=x['timestamp'],commence_time=e.get('commence_time'),event_id=e.get('id'),
       home_team=e.get('home_team'),away_team=e.get('away_team'),bookmaker=b.get('key'),market=m['key'],
       outcome=o.get('name'),point=o.get('point'),price=o.get('price')))
 return pd.DataFrame(rows,columns=COLS)

def main():
 out=S/'compact';out.mkdir(parents=True,exist_ok=True)
 mode=sys.argv[1] if len(sys.argv)>1 else 'existing'
 files=[]
 if mode=='existing':
  for root,dirs,fs in os.walk(B):
   if Path(root).name=='nfl_open_afl14':
    dirs[:]=[];continue
   for f in fs:
    p=Path(root)/f
    if p.suffix in ['.parquet','.json','.jsonl','.csv']:files.append(p)
 else:
  files=sorted((B/'nfl_open_afl14').glob('*.json'))
 files=sorted(files)
 buf=[];inv=[];nbuf=0;chunk=0;minmem=avail()
 def flush():
  nonlocal buf,nbuf,chunk
  if not buf:return
  d=pd.concat(buf,ignore_index=True)
  d=d.drop_duplicates(['sport','event_id','t','bookmaker','market','line'])
  for c in ['sport','game_date','home_team','away_team','bookmaker','market','source']:
   d[c]=d[c].astype('category')
  d['p1']=d.p1.astype('float32');d['p2']=d.p2.astype('float32')
  d['t']=d.t.astype('int64');d['start']=d.start.astype('int64')
  assert (d.game_date.astype(str)>MAX).sum()==0
  d.to_parquet(out/f'{mode}_{chunk:03d}.parquet',index=False,compression='zstd')
  chunk+=1;buf=[];nbuf=0
  gc.collect();pa.default_memory_pool().release_unused()
 for i,p in enumerate(files):
  low=str(p).lower()
  assert not any(z in low for z in ['.db','.sqlite','-wal','-shm','api_key'])
  rel=str(p.relative_to(B))
  rec=dict(path=rel,bytes=p.stat().st_size,rows=0,paired=0,dropped_cutoff=0,kind='metadata')
  d=None
  try:
   if mode!='existing':
    x=json.load(open(p));d=pd.DataFrame(x.get('rows',[]),columns=COLS);rec['kind']='fetched'
   elif rel.startswith(('game_snapshots/','event_odds/')) and p.suffix=='.parquet':
    pf=pq.ParquetFile(p)
    rec['rows']=pf.metadata.num_rows
    d=pf.read(columns=COLS).to_pandas()
    rec['kind']='odds'
   elif rel.startswith('_probes/') and p.suffix=='.json':
    d=probe(p);rec['kind']='probe'
   else:
    if p.suffix=='.parquet':
     pf=pq.ParquetFile(p);rec['rows']=pf.metadata.num_rows
   if d is not None:
    if mode!='existing' or rec['kind']=='probe':rec['rows']=len(d)
    q,drop=pair(d);rec['dropped_cutoff']=drop
    if len(q):
     q['source']='fetched_afl14' if mode!='existing' else rel.split('/')[0]
     rec['paired']=len(q);rec['max_game_date']=str(q.game_date.max())
     rec['min_game_date']=str(q.game_date.min())
     rec['sports']=','.join(sorted(q.sport.unique()))
     buf.append(q);nbuf+=len(q)
  except Exception as e:
   rec['error']=f'{type(e).__name__}: {e}'
  inv.append(rec)
  if nbuf>=400000 or (i+1)%3000==0:flush()
  if (i+1)%2000==0:
   m=avail();minmem=min(minmem,m)
   print(i+1,len(files),'available GiB',round(m,2),flush=True)
   if m<3:
    flush()
    while avail()<3:
     print('waiting for shared memory',flush=True);time.sleep(10)
 flush()
 pd.DataFrame(inv).to_parquet(S/f'inventory_{mode}.parquet',index=False,compression='zstd')
 print('finished',len(files),'chunks',chunk,'errors',sum('error' in x for x in inv),'min available',round(minmem,2),flush=True)

if __name__=='__main__':main()
