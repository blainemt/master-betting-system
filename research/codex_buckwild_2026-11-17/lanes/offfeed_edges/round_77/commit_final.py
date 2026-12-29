"""Commit only round-owned files plus our scoreboard append using a private index and HEAD CAS."""
import os, pathlib, subprocess, time
root=pathlib.Path('/workspace/master-betting'); os.chdir(root)
round_dir=pathlib.Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_77')
board=pathlib.Path('research/codex_buckwild_2026-11-17/SCOREBOARD.md')
entry=(round_dir/'SCOREBOARD_ENTRY.md').read_bytes()
with open(board,'rb') as f: present=entry in f.read()
if not present:
 fd=os.open(board,os.O_WRONLY|os.O_APPEND)
 try: os.write(fd,entry)
 finally: os.close(fd)
files=['REPORT.md','SCOREBOARD_ENTRY.md','IDEAS_AND_CLAIM.md','score.py','results.json','verify.py','verification.json','build_source.py','historical_opponent_index.csv','reconcile.py','reconciliation.json','settlement_receipts.json','refresh_status.py','results/STATUS.md','credit_balance.py','credit_balance.json','commit_final.py']
env=os.environ.copy();env['GIT_INDEX_FILE']='/tmp/offfeed_round77_final_private.index'
def git(*args, data=None, check=True):
 return subprocess.run(['git',*args],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,check=check)
ref=git('symbolic-ref','-q','HEAD').stdout.decode().strip()
assert ref.startswith('refs/heads/')
for attempt in range(12):
 head=git('rev-parse',ref).stdout.decode().strip()
 git('read-tree',head)
 git('add','--',*[str(round_dir/f) for f in files])
 old=git('show',f'{head}:{board}').stdout
 blob=old if entry in old else old+entry
 oid=git('hash-object','-w','--stdin',data=blob).stdout.decode().strip()
 git('update-index','--add','--cacheinfo','100644',oid,str(board))
 tree=git('write-tree').stdout.decode().strip()
 commit=git('commit-tree',tree,'-p',head,'-m','Complete off-feed round 77 NHL opponent test').stdout.decode().strip()
 update=git('update-ref','-m','commit: off-feed round 77',ref,commit,head,check=False)
 if update.returncode==0:
  print(f'Committed {commit}; scoreboard entry appended without staging other changes.')
  break
 time.sleep(2)
else: raise SystemExit('HEAD kept changing; report and scoreboard append left in working tree without final commit')
