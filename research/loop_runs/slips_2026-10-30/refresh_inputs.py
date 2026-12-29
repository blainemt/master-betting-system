"""Bounded public research refresh; all caches stay in this slips directory."""
import sys
sys.dont_write_bytecode=True
import json,shutil,importlib.util
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).parent;sys.path.insert(0,str(ROOT))
def main(label='refresh'):
 target=OUT/'raw/moreless_refresh';target.mkdir(exist_ok=True)
 source=ROOT/'research/loop_runs/moreless_2026-10-30'
 # Read other job's source; copies and every output belong exclusively to this job.
 a=(source/'audit.py').read_text().replace('OUT=Path(__file__).parent;',"OUT=Path(__file__).parent/'raw/moreless_refresh';")
 (OUT/'_moreless_audit.py').write_text(a)
 b=(source/'preview_build.py').read_text().replace('from audit import ','from _moreless_audit import ')
 (OUT/'_moreless_preview.py').write_text(b)
 for name in ['results.json','prior_toi.json']:
  if (source/name).exists():shutil.copyfile(source/name,target/name)
 sys.path.insert(0,str(OUT));import _moreless_preview as mod
 from feeds import dabble_board as board
 get=board._get;receipts=[]
 def cached_get(url,timeout=20):
  data=get(url,timeout=timeout);at=datetime.now(timezone.utc).isoformat();fn=f'public_{label}_{len(receipts):02}.json';(target/fn).write_text(json.dumps(dict(url=url,fetched_at=at,body=data),indent=1)+'\n');receipts.append(dict(url=url,fetched_at=at,file=fn));return data
 board._get=cached_get
 payload=board.fetch(leagues=('nba','nhl'));(target/f'dabble_{label}.json').write_text(json.dumps(payload,indent=1)+'\n')
 mod.build(payload,label)
 shutil.copyfile(target/f'preview_contracts_{label}.json',OUT/'raw/current_contracts.json')
 (target/f'fetch_receipts_{label}.json').write_text(json.dumps(receipts,indent=2)+'\n')
 print(dict(label=label,fetched_at=payload['fetched_at'],errors=payload['errors'],rows=len(payload['rows'])),flush=True)
if __name__=='__main__':main(sys.argv[1] if len(sys.argv)>1 else 'refresh')
