"""Commit round files plus only this round's scoreboard append with a private index and HEAD CAS."""
import os,pathlib,subprocess,time
root=pathlib.Path('/workspace/master-betting');os.chdir(root)
d=pathlib.Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_78');board=pathlib.Path('research/codex_buckwild_2026-11-17/SCOREBOARD.md');entry=(d/'SCOREBOARD_ENTRY.md').read_bytes()
if entry not in board.read_bytes():
 fd=os.open(board,os.O_WRONLY|os.O_APPEND)
 try:os.write(fd,entry)
 finally:os.close(fd)
files=['REPORT.md','SCOREBOARD_ENTRY.md','IDEAS_AND_CLAIM.md','score.py','results.json','rink_hits_index.csv','verify.py','verification.json','reconcile.py','reconciliation.json','settlement_receipts.json','refresh_status.py','results/STATUS.md','credit_balance.py','credit_balance.json','commit_round.py','commit_final.py']
env=os.environ.copy();env['GIT_INDEX_FILE']='/tmp/offfeed78_final_private.index'
def git(*args,data=None,check=True):return subprocess.run(['git',*args],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,check=check)
ref=git('symbolic-ref','-q','HEAD').stdout.decode().strip();assert ref.startswith('refs/heads/')
for attempt in range(20):
 head=git('rev-parse',ref).stdout.decode().strip();git('read-tree',head);git('add','--',*[str(d/f) for f in files])
 old=git('show',f'{head}:{board}').stdout;blob=old if entry in old else old+entry
 oid=git('hash-object','-w','--stdin',data=blob).stdout.decode().strip();git('update-index','--add','--cacheinfo','100644',oid,str(board))
 tree=git('write-tree').stdout.decode().strip();commit=git('commit-tree',tree,'-p',head,'-m','Complete off-feed round 78 NHL rink hits test').stdout.decode().strip()
 if git('update-ref','-m','commit: offfeed round 78',ref,commit,head,check=False).returncode==0:
  print(commit);break
 time.sleep(2)
else:raise SystemExit('HEAD changed repeatedly; no final commit')
