#!/usr/bin/env python3
import os,sys,json,csv,re,datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from afl13_pack import *

def main():
 B=J/'afl13_stage'/'market';B.mkdir(parents=True,exist_ok=True)
 jsonl(B,R/'research/claude_architect/reports/CLA-086_scripts/nfl_feat.jsonl','nfl_feat.jsonl',['d'])
 put(B,J/'afl12_hist_raw/data/raw/nfl_games.csv','nfl_games.csv')
 put(B,J/'afl12_hist_raw/research/freebuff_runs/gh003_work/gh003_sbr_odds_store.parquet','sbr.parquet')
 put(B,J/'afl12_hist_raw/research/runpod_gpu/batch12_build/data/sharp_event_odds.parquet','sharp_event_odds.parquet')
 put(B,J/'afl12_inputs/historical.parquet','historical.parquet')
 put(B,J/'afl10_inputs/crossbook.parquet','crossbook.parquet')
 put(B,J/'afl7_inputs/team_mapping.json','team_mapping.json')
 put(B,Path('/tmp/afl10_stage/event_consensus.parquet'),'event_consensus.parquet')
 put(B,Path('/tmp/afl10_stage/snapshot_consensus.parquet'),'snapshot_consensus.parquet')

 inv=json.load(open(J/'afl13_stage/paid_inventory_files.json'))
 out=[]
 for x in inv:
  p=R/x['path'];y=dict(x)
  y['modified_pt']=__import__('datetime').datetime.fromtimestamp(x['mtime']).isoformat(timespec='seconds')
  y.pop('mtime',None)
  try:
   safe(p)
   keys=[];sample=None
   if p.suffix=='.csv':
    with open(p,newline='') as f:
     rd=csv.reader(f);keys=next(rd,[])
   elif p.suffix=='.jsonl':
    with open(p) as f:
     for l in f:
      if l.strip():
       sample=json.loads(l);break
    if isinstance(sample,dict):keys=list(sample)
   elif p.suffix=='.parquet':
    import pyarrow.parquet as pq
    f=pq.ParquetFile(p);keys=f.schema_arrow.names;y['rows']=f.metadata.num_rows
   elif p.suffix=='.json':
    if p.stat().st_size<2_000_000:
     sample=json.load(open(p))
     if isinstance(sample,dict):keys=list(sample)[:60]
     elif isinstance(sample,list) and sample and isinstance(sample[0],dict):keys=list(sample[0])
   y['columns']=keys[:100]
   y['date_columns']=[k for k in keys if re.search(r'(^|_)(date|day|time|ts|asof|as_of|captured|snapshot|week|season)($|_)',k,re.I) or k in ['d','as_of_date','captured_at_utc']]
  except Exception as e:y['inventory_error']=str(e)
  out.append(y)

 # Directory-level inventory for the partitioned Odds API archive.
 for typ in ['event_odds','game_snapshots','events','targets']:
  base=R/'data/odds_api_historical'/typ
  for sp in sorted(os.listdir(base)):
   groups={}
   for dp,dn,fn in os.walk(base/sp):
    for f in fn:
     if not f.endswith(('.parquet','.jsonl','.json','.csv')):continue
     if any(z in f.lower() for z in ['.db','.sqlite','-wal','-shm']):continue
     p=Path(dp)/f
     k=str(Path(dp).relative_to(R))
     g=groups.setdefault(k,dict(source='odds_api',path=k,partition=True,files=0,bytes=0))
     g['files']+=1;g['bytes']+=p.stat().st_size
   out.extend(groups.values())
 json.dump(out,open(B/'paid_inventory.json','w'),indent=1)
 print('market bytes',sum(p.stat().st_size for p in B.rglob('*') if p.is_file()),'inventory',len(out))
if __name__=='__main__':main()
