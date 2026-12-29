"""Commit round artifacts and append-only scoreboard update with HEAD CAS."""
import os,subprocess,time
from pathlib import Path
os.chdir('/workspace/master-betting')
base=Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_92')
score='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
files=['COACH_PROMPTS.md','PREREG.md','REPORT.md','IDEAS_AND_CLAIM.md','SCOREBOARD_ENTRY.md','parser.py','test_parser.py','audit_pages.py','coverage.json','goalie_transitions.py','goalie_transitions.json','refresh_status.py','results/STATUS.md','credit_balance.py','credit_balance.json','fc_balance_cache.json','commit_round.py','commit_final.py']
section='''\n### Off-feed round 92 — goalie receipts, paper only\n\nNHL goalie-page coverage: 42 pages, 45 provisional changes to confirmed, zero verified first-public news / same-side priced-depth signals, and 0 economic tests. Model-versus-native-ask log loss, calibration and ROI at ask/+1¢ are unknown. Existing NBA scorer and NFL/CFB wind paper reconciliations by market, including intervals and limits, remain [here](lanes/offfeed_edges/round_92/SCOREBOARD_ENTRY.md). Round-built 750x+ / maker-priced / verified +EV / settled / hits: 0/0/0/0/0. Day-wide counts, joint chance and actual fill unknown. Gross break-even at 750x/1000x: .133333%/.100000%. No promotion. [Report](lanes/offfeed_edges/round_92/REPORT.md); [prereg](lanes/offfeed_edges/round_92/PREREG.md) `bad82fd61`.\n'''.encode()
env=dict(os.environ,GIT_INDEX_FILE='/tmp/offfeed_r92_final_%d.index'%os.getpid())
def git(*args,input=None):return subprocess.run(['git',*args],input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,env=env).stdout
for attempt in range(60):
 head=git('rev-parse','HEAD').decode().strip();git('read-tree',head);updates=[]
 for name in files:
  path=base/name; blob=git('hash-object','-w','--stdin',input=path.read_bytes()).decode().strip();updates.append(f'100644 {blob}\t{path}\0'.encode())
 old=git('show',head+':'+score)
 if section not in old:
  blob=git('hash-object','-w','--stdin',input=old+section).decode().strip();updates.append(f'100644 {blob}\t{score}\0'.encode())
 git('update-index','-z','--index-info',input=b''.join(updates));tree=git('write-tree').decode().strip();commit=git('commit-tree',tree,'-p',head,'-m','Report off-feed goalie receipt audit round 92').decode().strip()
 result=subprocess.run(['git','update-ref','HEAD',commit,head],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 if result.returncode==0:
  current=Path(score).read_bytes()
  if section not in current:
   fd=os.open(score,os.O_WRONLY|os.O_APPEND);os.write(fd,section);os.close(fd)
  print('commit',commit,'parent',head,'attempt',attempt+1);break
 time.sleep(.5)
else:raise RuntimeError('HEAD changed too often')
