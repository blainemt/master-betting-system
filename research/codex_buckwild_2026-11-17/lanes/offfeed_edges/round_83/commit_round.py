"""Append only this round's scoreboard entry and commit own files using a private index."""
import os,subprocess,time
from pathlib import Path
os.chdir('/workspace/master-betting')
rnd=Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_83')
score=Path('research/codex_buckwild_2026-11-17/SCOREBOARD.md')
entry=(rnd/'SCOREBOARD_ENTRY.md').read_bytes();marker='### Off-feed edges round 83 — NHL home'.encode()
if marker not in score.read_bytes():
 fd=os.open(score,os.O_WRONLY|os.O_APPEND)
 try:assert os.write(fd,entry)==len(entry)
 finally:os.close(fd)
files=[rnd/n for n in ('REPORT.md','SCOREBOARD_ENTRY.md','IDEAS_AND_CLAIM.md','study.py','results.json','verification.json','verify.py','refresh_status.py','results/STATUS.md','credit_balance.py','credit_balance.json','commit_prereg.py','commit_round.py')]
env=dict(os.environ,GIT_INDEX_FILE='/tmp/offfeed_r83_final_'+str(os.getpid())+'.index')
def run(*args,input=None):return subprocess.run(['git',*args],input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,env=env).stdout
branch=run('symbolic-ref','-q','HEAD').decode().strip()
for _ in range(100):
 if Path('.git/index.lock').exists():time.sleep(20)
 head=run('rev-parse','HEAD').decode().strip();run('read-tree',head);run('add','--',*[str(x) for x in files])
 old=run('show',head+':'+str(score));merged=old if marker in old else old+entry
 blob=run('hash-object','-w','--stdin',input=merged).decode().strip();run('update-index','--add','--cacheinfo','100644',blob,str(score))
 tree=run('write-tree').decode().strip();new=run('commit-tree',tree,'-p',head,'-m','offfeed round 83: test rink shot asymmetry').decode().strip()
 if subprocess.run(['git','update-ref','-m','offfeed round 83',branch,new,head],capture_output=True).returncode==0:
  print('committed',new);break
 time.sleep(.3)
else:raise RuntimeError('HEAD kept changing; files remain in working tree')
