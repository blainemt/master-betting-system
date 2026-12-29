"""Commit only this round and an append-only scoreboard entry; retry HEAD races."""
import os,subprocess,time
from pathlib import Path
os.chdir('/workspace/master-betting')
base=Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_93')
score='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
files=['COACH_PROMPTS.md','PREREG.md','REPORT.md','IDEAS_AND_CLAIM.md','SCOREBOARD_ENTRY.md','SCOREBOARD_APPEND.md','practice_parser.py','test_practice_parser.py','audit_practice.py','practice_coverage.json','audit_stdout.json','refresh_status.py','results/STATUS.md','forward_counts.py','forward_counts.json','credit_balance.py','credit_balance.json','fc_balance_cache.json','commit_final.py']
section=(base/'SCOREBOARD_APPEND.md').read_bytes()
env=dict(os.environ,GIT_INDEX_FILE='/tmp/offfeed93_final_%d.index'%os.getpid())
def git(*args,data=None):return subprocess.run(['git',*args],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,env=env).stdout
for attempt in range(60):
 head=git('rev-parse','HEAD').decode().strip();git('read-tree',head);updates=[]
 for name in files:
  path=base/name;blob=git('hash-object','-w','--stdin',data=path.read_bytes()).decode().strip();updates.append(f'100644 {blob}\t{path}\0'.encode())
 old=git('show',head+':'+score)
 if section not in old:
  blob=git('hash-object','-w','--stdin',data=old+section).decode().strip();updates.append(f'100644 {blob}\t{score}\0'.encode())
 git('update-index','-z','--index-info',data=b''.join(updates));tree=git('write-tree').decode().strip();new=git('commit-tree',tree,'-p',head,'-m','Report off-feed NFL practice source round 93').decode().strip()
 if subprocess.run(['git','update-ref','HEAD',new,head],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:
  if section not in Path(score).read_bytes():
   fd=os.open(score,os.O_WRONLY|os.O_APPEND);os.write(fd,section);os.close(fd)
  print('commit',new,'parent',head,'attempt',attempt+1);break
 time.sleep(.5)
else:raise RuntimeError('HEAD contention')
