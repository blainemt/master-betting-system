from pathlib import Path
import gzip,hashlib,json
D=Path('research/model_continuous/round_435');S=Path('research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6');m={}
for name in ('grades','forecasts'):
 p=S/(name+'.jsonl');a=p.read_bytes();b=p.read_bytes();assert a==b, f'{name} changed during snapshot'; (D/(name+'.jsonl.gz')).write_bytes(gzip.compress(a,mtime=0));m[name]={'sha256':hashlib.sha256(a).hexdigest(),'lines':len(a.splitlines())}
(D/'snapshot_manifest.json').write_text(json.dumps(m,indent=2)+'\n');print(json.dumps(m,indent=2))
