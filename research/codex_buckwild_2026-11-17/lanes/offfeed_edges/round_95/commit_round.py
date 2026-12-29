"""Locally commit only round 95 and its scoreboard appendix, preserving other lanes' edits."""
import os,subprocess,time
from pathlib import Path
root=Path('/workspace/master-betting');os.chdir(root)
r=Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_95')
score='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
paths=[r/x for x in ['collect.py','study.py','verify.py','verification.json','collection.json','players_hits_blocks.csv.gz','results.json','refresh_status.py','forward_counts.py','forward_counts.json','credit_balance.py','credit_balance.json','fc_balance_cache.json','results/STATUS.md','IDEAS_AND_CLAIM.md','REPORT.md','SCOREBOARD_ENTRY.md','commit_round.py']]
env=dict(os.environ,GIT_INDEX_FILE=f'/tmp/offfeed_round95_final_{os.getpid()}',GIT_TERMINAL_PROMPT='0')
def run(args,**kw):return subprocess.run(['git',*args],env=env,check=True,stdout=subprocess.PIPE,**kw).stdout
addition='\n'+(r/'SCOREBOARD_ENTRY.md').read_text()+'\n'
for attempt in range(12):
 base=run(['rev-parse','HEAD']).decode().strip()
 run(['read-tree',base]);run(['add','--',*[str(p) for p in paths]])
 old=run(['show',f'{base}:{score}']).decode()
 if '### Off-feed lane round 95 — player hits and blocks' not in old:old+=addition
 blob=run(['hash-object','-w','--stdin'],input=old.encode()).decode().strip()
 run(['update-index','--add','--cacheinfo',f'100644,{blob},{score}'])
 tree=run(['write-tree']).decode().strip()
 commit=run(['commit-tree',tree,'-p',base],input=b'offfeed round 95 test NHL hits and blocks\n').decode().strip()
 result=subprocess.run(['git','update-ref','-m','offfeed round 95 complete','HEAD',commit,base],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 if result.returncode==0:
  print('committed',commit);break
 print('HEAD changed; retrying',attempt+1,flush=True);time.sleep(1)
else:raise SystemExit('Unable to update HEAD after retries')
