"""Commit round files and only this round's scoreboard append on the newest HEAD."""
import os,subprocess,time
from pathlib import Path
root=Path('/workspace/master-betting');os.chdir(root)
dir='research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_80/'
names=['REPORT.md','SCOREBOARD_ENTRY.md','IDEAS_AND_CLAIM.md','COACH_PROMPTS.md','PREREG.md','PREREG_v2.md','arena_2024.csv','arena_2025.csv','arena_v2_2024.csv','arena_v2_2025.csv','credit_balance.json','credit_balance.py','reconcile.py','reconciliation.json','refresh_status.py','results/STATUS.md','results.json','results_v2.json','settlement_receipts.json','study.py','study_v2.py','verification.json','verify.py','commit_round.py']
score='research/codex_buckwild_2026-11-17/SCOREBOARD.md';entry=Path(dir+'SCOREBOARD_ENTRY.md').read_bytes()
env=os.environ.copy();env['GIT_INDEX_FILE']='/tmp/offfeed_round80_final.index'
def g(*args,**kwargs): return subprocess.run(['git',*args],env=env,check=True,stdout=subprocess.PIPE,**kwargs).stdout
for attempt in range(12):
 if Path('.git/index.lock').exists(): time.sleep(20)
 head=g('rev-parse','HEAD').strip().decode(); existing=g('show',head+':'+score)
 g('read-tree',head); g('add','--',*[dir+n for n in names])
 if b'### Off-feed edges round 80 ' not in existing:
  blob=g('hash-object','-w','--stdin',input=existing+entry).strip().decode()
  g('update-index','--add','--cacheinfo',f'100644,{blob},{score}')
 try:
  print(g('commit','-m','offfeed round 80: test rink asymmetry and grade paper').decode());break
 except subprocess.CalledProcessError:
  if attempt==11: raise
  time.sleep(2)
