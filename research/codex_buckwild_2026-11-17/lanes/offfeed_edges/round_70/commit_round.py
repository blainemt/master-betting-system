"""Commit this round and append its scoreboard entry with a private index and HEAD CAS."""
import os,subprocess,time
from pathlib import Path
root=Path('/workspace/master-betting');os.chdir(root)
lane=Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_70')
board='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
entry=(lane/'SCOREBOARD_ENTRY.md').read_bytes()
marker='## Off-feed edges round 70 — wind timing and forward reconciliation'.encode()
env=dict(os.environ,GIT_INDEX_FILE='/tmp/codex_offfeed70_final_index')
def run(*args,data=None):return subprocess.run(['git',*map(str,args)],input=data,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
files=['COACH_PROMPTS.md','PREREG.md','REPORT.md','IDEAS_AND_CLAIM.md','SCOREBOARD_ENTRY.md','report_status.py','results/STATUS.md','status_fast.py','status_fast.json','credit_balance.py','credit_balance.json','fc_balance_cache.json','reconcile.py','reconcile.log','reconcile_retry.log','reconcile_final.log','reconciliation_initial.json','reconciliation.json','settlement_receipts_initial.json','settlement_receipts.json','paired_wind.py','paired_wind_results.json','ask_scores.py','ask_scores.json','goalie_receipts.py','goalie_candidates.json','commit_round.py']
for attempt in range(60):
 parent=run('rev-parse','HEAD').decode().strip();run('read-tree',parent);run('add','--',*[lane/f for f in files]);old=run('show',parent+':'+board);new=old if marker in old else old+entry
 blob=run('hash-object','-w','--stdin',data=new).decode().strip();run('update-index','--add','--cacheinfo','100644',blob,board);tree=run('write-tree').decode().strip();commit=run('commit-tree',tree,'-p',parent,'-m','offfeed 70 reconcile forward papers and test entry timing').decode().strip()
 result=subprocess.run(['git','update-ref','-m','offfeed round 70 final','HEAD',commit,parent],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 if result.returncode==0:
  path=Path(board)
  if marker not in path.read_bytes():
   with path.open('ab') as f:f.write(entry)
  print(commit);break
 time.sleep(1)
else:raise RuntimeError('Concurrent HEAD movement prevented the local commit')
