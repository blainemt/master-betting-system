"""Commit round and append only its scoreboard text despite shared Git activity."""
import fcntl,os,subprocess,time
from pathlib import Path
root=Path('/workspace/master-betting');os.chdir(root)
lane=Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_71')
board='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
entry=(lane/'SCOREBOARD_ENTRY.md').read_bytes();marker='## Off-feed edges round 71 — paired wind sides'.encode()
env=dict(os.environ,GIT_INDEX_FILE='/tmp/codex_offfeed71_final_index')
def git(*args,data=None):return subprocess.run(['git',*map(str,args)],input=data,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
files=['COACH_PROMPTS.md','PREREG.md','REPORT.md','IDEAS_AND_CLAIM.md','SCOREBOARD_ENTRY.md','wind_sides.py','wind_sides_results.json','quote_audit.py','quote_audit.json','goalie_transitions.py','goalie_transitions.json','report_status.py','results/STATUS.md','status_fast.py','status_fast.json','credit_balance.py','credit_balance.json','fc_balance_cache.json','commit_round.py']
with open(board,'a+b') as b:
 fcntl.flock(b,fcntl.LOCK_EX)
 for attempt in range(60):
  parent=git('rev-parse','HEAD').decode().strip();git('read-tree',parent);git('add','--',*[lane/f for f in files]);old=git('show',parent+':'+board);new=old if marker in old else old+entry
  blob=git('hash-object','-w','--stdin',data=new).decode().strip();git('update-index','--add','--cacheinfo','100644',blob,board);tree=git('write-tree').decode().strip();commit=git('commit-tree',tree,'-p',parent,'-m','offfeed 71 audit paired wind markets and goalie receipts').decode().strip()
  result=subprocess.run(['git','update-ref','-m','offfeed round 71 final','HEAD',commit,parent],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  if result.returncode==0:
   b.seek(0);contents=b.read()
   if marker not in contents:b.seek(0,2);b.write(entry);b.flush();os.fsync(b.fileno())
   print(commit);break
  time.sleep(1)
 else:raise RuntimeError('Concurrent HEAD movement prevented local commit')
