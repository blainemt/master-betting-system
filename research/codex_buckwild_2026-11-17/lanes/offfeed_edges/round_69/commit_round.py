"""Private-index, compare-and-swap commit; never stage other lanes or modify their index."""
import os,subprocess,time
from pathlib import Path
root=Path('/workspace/master-betting');os.chdir(root)
lane=Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_69')
board='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
entry=(lane/'SCOREBOARD_ENTRY.md').read_bytes()
marker='## Off-feed edges round 69 — NHL shots and forward reconciliation'.encode()
env=dict(os.environ,GIT_INDEX_FILE='/tmp/codex_offfeed69_final_index')
def run(*a,data=None):return subprocess.run(['git',*map(str,a)],input=data,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
files=['COACH_PROMPTS.md','PREREG.md','PREREG_v2.md','REPORT.md','IDEAS_AND_CLAIM.md','SCOREBOARD_ENTRY.md','collect_players.py','players.csv.gz','source_audit.json','test_players.py','player_results.json','test_global.py','player_global_results.json','report_status.py','results/STATUS.md','status_fast.py','status_fast.json','credit_balance.py','credit_balance.json','reconcile.py','reconciliation.json','settlement_receipts.json','commit_round.py']
for attempt in range(60):
 parent=run('rev-parse','HEAD').decode().strip();run('read-tree',parent);run('add','--',*[lane/f for f in files]);old=run('show',parent+':'+board);new=old if marker in old else old+entry
 blob=run('hash-object','-w','--stdin',data=new).decode().strip();run('update-index','--add','--cacheinfo','100644',blob,board);tree=run('write-tree').decode().strip();commit=run('commit-tree',tree,'-p',parent,'-m','offfeed 69 test NHL player rink calibration').decode().strip()
 r=subprocess.run(['git','update-ref','-m','offfeed 69 final','HEAD',commit,parent],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 if r.returncode==0:
  path=Path(board)
  if marker not in path.read_bytes():
   with path.open('ab') as f:f.write(entry)
  print(commit);break
 time.sleep(1)
else:raise RuntimeError('Concurrent HEAD movement prevented the commit')
