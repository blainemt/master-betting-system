#!/usr/bin/env python3
import os,json,re,shutil,sys
from pathlib import Path
import pyarrow.parquet as pq
F=Path('/workspace/master-betting/research/agent37_fleet');J=F/'jobs';D=J/'afl13_inputs'
D.mkdir(exist_ok=True)
def link(src,dst):
 src=Path(src);dst=D/dst;dst.parent.mkdir(parents=True,exist_ok=True)
 assert not src.is_symlink(),src
 low=str(src).lower()
 assert not any(x in low for x in ['.db','.sqlite','-wal','-shm','api_key']),src
 if dst.exists():
  if os.path.samefile(src,dst):return
  dst.unlink()
 try:os.link(src,dst)
 except OSError:shutil.copy2(src,dst)

for kind in ['timing','market']:
 b=F/('outputs/afl13_staging_timing_retry3' if kind=='timing' else 'outputs/afl13_staging_market')
 s=json.load(open(b/'summary.json'))
 assert all(j['status']=='succeeded' for j in s['jobs']),kind
 assert not s.get('cleanup_errors'),s.get('cleanup_errors')
 for p in sorted((b/'000/output').iterdir()):
  if p.is_file():link(p,p.name)
for p in sorted((J/'afl13_supplement').glob('*.parquet')):link(p,p.name)
for n in ['contracts.parquet','quote_events.parquet']:link(J/'afl13_supplement'/n,n)
link(J/'afl7_inputs/team_mapping.json','team_mapping.json')

# Refresh registry with final AFL-12 files.
R=J/'afl13_stage/registry'
for p in sorted(R.rglob('*')):
 if not p.is_file():continue
 rel=p.relative_to(R)
 current=F/rel
 src=current if current.is_file() else p
 link(src,Path('registry')/rel)

def batch(p):
 s=str(p)
 if 'afl3_priced_tail_and_piecewise_cal' in s:return 4
 m=re.search(r'afl(\d+)',s)
 return int(m.group(1)) if m else None

meta={'files':{},'protected_databases_staged':0,'max_game_date':None,'rows_ge_2026_12_27':0}
core={'NBA','NFL','NHL','NCAAB','NCAAF','MLB'}
for p in sorted(D.rglob('*')):
 if not p.is_file() or p.name=='inputs_meta.json':continue
 rel=str(p.relative_to(D))
 low=rel.lower()
 assert not any(x in low for x in ['.db','.sqlite','-wal','-shm','api_key']),rel
 info={'bytes':p.stat().st_size}
 if p.suffix=='.parquet':
  f=pq.ParquetFile(p);names=f.schema_arrow.names
  cols=[c for c in ['game_date','history_date','sb_date','date','max_game_date','sport'] if c in names]
  info.update(rows=f.metadata.num_rows,dates={})
  assert not any(any(b in c.lower() for b in ['star_absent','co_star','ctg_team','cla-093']) for c in names),rel
  if cols:
   for rb in f.iter_batches(batch_size=50000,columns=cols):
    for c in cols:
     vals=set(x for x in rb.column(c).to_pylist() if x is not None)
     if c=='sport':
      assert vals<=core,(rel,vals-core)
     else:
      ds=[str(x)[:10] for x in vals]
      bad=[x for x in ds if x>='2026-12-27']
      assert not bad,(rel,c,bad[:5])
      if ds:
       mx=max(ds+[meta['max_game_date'] or ''])
       meta['max_game_date']=mx
       prev=info['dates'].get(c)
       info['dates'][c]=max([max(ds)]+([prev] if prev else []))
 meta['files'][rel]=info
json.dump(meta,open(D/'inputs_meta.json','w'),indent=2)

jobs=[]
paid={18:'NBA',19:'NFL',20:'NHL',21:'NCAAF',22:'MLB',23:'NCAAB',24:'NBA',25:'NFL',26:'NHL',27:'NCAAF',28:'NCAAB'}
assigned={30:[1,2],31:[3,4],32:[5,6],33:[7,8],34:[9,10],35:list(range(1,13))}
for s in range(36):
 if s<=8:
  tr=1;ins=['contracts.parquet','quote_events.parquet','canonical_tipoff_utc.parquet']
  if s==0:ins+=['tipoff_sources.parquet','timing_staging.json']
 elif s<=17:
  tr=2;ins=['nfl_games.parquet']
  if s==17:ins+=['nfl_event_odds.parquet','nfl_odds_api_sharp.parquet','team_mapping.json']
 elif s<=29:
  tr=3
  ins=[f'paid_{paid[s]}.parquet'] if s in paid else [f'paid_{x}.parquet' for x in sorted(core)]
  if 24<=s<=28:ins+=['canonical_tipoff_utc.parquet']
 else:
  tr=4
  # Each shard receives a directory named registry.
  sub=J/'afl13_stage'/f'registry_shard_{s}'/'registry'
  for p in sorted((D/'registry').rglob('*')):
   if p.is_file() and batch(p.relative_to(D/'registry')) in assigned[s]:
    q=sub/p.relative_to(D/'registry');q.parent.mkdir(parents=True,exist_ok=True)
    if not q.exists():
     try:os.link(p,q)
     except OSError:shutil.copy2(p,q)
  ins=[]
 paths=[str(D/n) for n in ins]
 if s>=30:paths=[str(D/'registry')] if s==35 else [str(sub)]
 for p in paths:assert Path(p).exists(),p
 total=sum(Path(p).stat().st_size if Path(p).is_file() else sum(q.stat().st_size for q in Path(p).rglob('*') if q.is_file()) for p in paths)
 assert total<60_000_000,(s,total)
 jobs.append(dict(name=f'{s:03d}_T{tr}',script='afl13_worker.py',args=['--shard',str(s)],inputs=paths))
json.dump({'jobs':jobs},open(J/'afl13_manifest.json','w'),indent=2)
print(json.dumps({k:v for k,v in meta.items() if k!='files'},indent=2))
for n,v in meta['files'].items():
 if not n.startswith('registry/'):print(n,v)
