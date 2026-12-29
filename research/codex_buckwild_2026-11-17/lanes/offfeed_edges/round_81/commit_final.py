"""Append scoreboard once and atomically commit only round files plus this entry."""
import os,subprocess,time
from pathlib import Path
os.chdir('/workspace/master-betting')
rd=Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_81')
score=Path('research/codex_buckwild_2026-11-17/SCOREBOARD.md')
entry=(rd/'SCOREBOARD_ENTRY.md').read_bytes(); marker=b'### Off-feed edges round 81 '
if marker not in score.read_bytes():
 fd=os.open(score,os.O_WRONLY|os.O_APPEND)
 try:os.write(fd,entry)
 finally:os.close(fd)
env=os.environ.copy();env['GIT_INDEX_FILE']='/tmp/offfeed_r81_final_atomic.index'
def g(*a,input=None):return subprocess.run(['git',*a],env=env,input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout.decode().strip()
files=['COACH_PROMPTS.md','PREREG.md','REPORT.md','SCOREBOARD_ENTRY.md','IDEAS_AND_CLAIM.md','study.py','results.json','verify.py','verification.json','refresh_status.py','results/STATUS.md','credit_balance.py','credit_balance.json','commit_prereg.py','commit_final.py']
for i in range(30):
 if Path('.git/index.lock').exists():time.sleep(20)
 head=g('rev-parse','HEAD');g('read-tree',head);g('add','--',*[str(rd/f) for f in files])
 old=subprocess.run(['git','show',head+':'+str(score)],env=env,check=True,stdout=subprocess.PIPE).stdout
 if marker not in old:
  blob=g('hash-object','-w','--stdin',input=old+entry);g('update-index','--add','--cacheinfo',f'100644,{blob},{score}')
 tree=g('write-tree');new=g('commit-tree',tree,'-p',head,'-m','offfeed round 81: evaluate rink shot classification')
 try:g('update-ref','HEAD',new,head);print(new,flush=True);break
 except subprocess.CalledProcessError:time.sleep(1)
else:raise SystemExit('HEAD moved too often; round files remain uncommitted')
