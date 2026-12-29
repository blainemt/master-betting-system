"""Commit only this round and its own shared-scoreboard append using a private index."""
import os,subprocess,time
from pathlib import Path
os.chdir('/workspace/master-betting')
e=os.environ.copy();e['GIT_INDEX_FILE']='/tmp/offfeed-r88-final-cas.index'
r='research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_88/'
score='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
files=['REPORT.md','SCOREBOARD_ENTRY.md','SCOREBOARD_APPEND.md','IDEAS_AND_CLAIM.md','credit_balance.json','credit_balance.py','discovery.json','live_check.py','quote_receipt.py','quote_receipt_v2.py','refresh_status.py','results/STATUS.md','test_error_receipt.py','test_quote_receipt.py','commit_round.py']
append=Path(r+'SCOREBOARD_APPEND.md').read_bytes(); marker='### Off-feed edges round 88 — live quote discovery failed'.encode()
def g(*a,input=None):return subprocess.run(['git',*a],input=input,env=e,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
for _ in range(30):
 if Path('.git/index.lock').exists():time.sleep(20);continue
 head=g('rev-parse','HEAD').decode().strip();g('read-tree',head)
 g('add','-f','--',*[r+f for f in files])
 base=g('show',head+':'+score)
 if marker not in base:
  blob=g('hash-object','-w','--stdin',input=base+append).decode().strip()
  g('update-index','--add','--cacheinfo','100644,'+blob+','+score)
 tree=g('write-tree').decode().strip();new=g('commit-tree',tree,'-p',head,'-m','offfeed r88: test quote receipt access and preserve errors').decode().strip()
 try:g('update-ref','HEAD',new,head);print(new,flush=True);break
 except subprocess.CalledProcessError:time.sleep(1)
else:raise SystemExit('HEAD contention; no final commit')
