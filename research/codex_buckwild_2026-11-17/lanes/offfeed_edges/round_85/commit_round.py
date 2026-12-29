import os,subprocess,time
from pathlib import Path
os.chdir('/workspace/master-betting')
r='research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_85/'
s='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
entry='\n\n### Off-feed round 85 — recent rink residual\n\n'+Path(r+'SCOREBOARD_ENTRY.md').read_text().split('\n',2)[2].replace('[Report](REPORT.md)','[Report](lanes/offfeed_edges/round_85/REPORT.md)')
fd=os.open(s,os.O_WRONLY|os.O_APPEND)
try:os.write(fd,entry.encode())
finally:os.close(fd)
e=os.environ.copy();e['GIT_INDEX_FILE']='/tmp/offfeed_r85_final_unique.index'
def git(*a,input=None):return subprocess.run(['git',*a],env=e,input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
paths=[r+x for x in ('study.py','verify.py','verification.json','results.json','REPORT.md','IDEAS_AND_CLAIM.md','SCOREBOARD_ENTRY.md','refresh_status.py','results/STATUS.md','credit_balance.py','credit_balance.json','commit_round.py')]
for i in range(30):
 if Path('.git/index.lock').exists():time.sleep(20);continue
 head=git('rev-parse','HEAD').decode().strip();git('read-tree',head);git('add','--',*paths)
 original=git('show',head+':'+s)
 blob=git('hash-object','-w','--stdin',input=original+entry.encode()).decode().strip()
 git('update-index','--add','--cacheinfo','100644',blob,s)
 tree=git('write-tree').decode().strip();new=git('commit-tree',tree,'-p',head,'-m','offfeed round 85: evaluate recent rink residual').decode().strip()
 try:git('update-ref','HEAD',new,head);print(new);break
 except subprocess.CalledProcessError:time.sleep(1)
else:raise SystemExit('Unable to commit; working files preserved')
