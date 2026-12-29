import json,gzip,shutil,sys,hashlib
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet');J=F/'jobs';I=J/'afl18_inputs'
A=Path('/workspace/master-betting/data/odds_api_historical/afl18_unseen')
O=F/'outputs/afl18_unseen_sharpsoft_confirmation'

if sys.argv[1]=='stage':
 plan=json.load(open(J/'afl18_work/fetch_plan.json'))
 n=0;missing=0
 with gzip.open(I/'snapshots18.jsonl.gz','wt',compresslevel=5) as out:
  for r in plan['requests']:
   p=A/f"{r['sport']}_{r['game_date']}_{r['phase']}.json.gz"
   if not p.exists():
    missing+=1;continue
   d=json.load(gzip.open(p,'rt'))
   assert d['game_date']<='2026-12-26'
   out.write(json.dumps(d,separators=(',',':'))+'\n');n+=1
 print('packed',n,'missing',missing,'bytes',(I/'snapshots18.jsonl.gz').stat().st_size)
 assert (I/'snapshots18.jsonl.gz').stat().st_size<60_000_000
 inputs=[str(J/'afl18_convert.py'),str(J/'afl18_frozen.py')]+[str(I/x) for x in ['snapshots18.jsonl.gz','scores18.parquet','team_aliases18.json','previous18.parquet','preregistration.json']]
 json.dump({'jobs':[{'name':'afl18_stage','script':str(J/'afl18_stage.py'),'inputs':inputs}]},open(J/'afl18_stage_manifest.json','w'),indent=2)
elif sys.argv[1]=='main':
 src=Path(sys.argv[2])
 for n in ['bets18.parquet','stage18_audit.json']:shutil.copy2(src/n,I/n)
 inputs=[str(I/x) for x in ['bets18.parquet','scores18.parquet','preregistration.json']]
 jobs=[]
 for s in range(36):
  tr=1 if s<16 else (2 if s<26 else 3)
  jobs.append(dict(name=f'{s:03d}_AFL18_T{tr}',script=str(J/'afl18_worker.py'),args=['--shard',str(s)],inputs=inputs))
 json.dump({'jobs':jobs},open(J/'afl18_manifest.json','w'),indent=2)
 V=J/'afl18_versions';V.mkdir(exist_ok=True)
 hashes={}
 for p in sorted(J.glob('afl18_*.py'))+[I/'preregistration.json',I/'bets18.parquet']:
  hashes[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
  if p.suffix in ['.py','.json']:shutil.copy2(p,V/p.name)
 json.dump(hashes,open(V/'hashes.json','w'),indent=2)
 print('main manifest ready',sum(Path(p).stat().st_size for p in inputs))
