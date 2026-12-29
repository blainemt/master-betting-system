import gzip,hashlib,json
from pathlib import Path
D=Path('research/model_continuous/round_436'); S=Path('research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6')
snap={}
for name in ('grades','forecasts'):
 p=S/(name+'.jsonl'); a=p.read_bytes(); b=p.read_bytes()
 if a!=b: raise RuntimeError(name+' changed during read; discard snapshots')
 snap[name]=a
for name,b in snap.items():
 p=S/(name+'.jsonl')
 if hashlib.sha256(p.read_bytes()).digest()!=hashlib.sha256(b).digest(): raise RuntimeError(name+' changed after read; discard snapshots')
for name,b in snap.items(): (D/(name+'.jsonl.gz')).write_bytes(gzip.compress(b,mtime=0))
(D/'snapshot_manifest.json').write_text(json.dumps({k:{'sha256':hashlib.sha256(v).hexdigest(),'lines':len(v.splitlines())} for k,v in snap.items()},indent=2)+'\n')
print((D/'snapshot_manifest.json').read_text())
