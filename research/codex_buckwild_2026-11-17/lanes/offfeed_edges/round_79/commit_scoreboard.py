"""Commit only this lane's appended scoreboard entry using a private index."""
import os, subprocess, time
from pathlib import Path
root=Path('/workspace/master-betting'); os.chdir(root)
path='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
entry=(root/'research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_79/SCOREBOARD_ENTRY.md').read_bytes()
env=os.environ.copy();env['GIT_INDEX_FILE']='/tmp/offfeed_round79_score_index'
def git(*args,**kw):return subprocess.run(['git',*args],env=env,check=True,stdout=subprocess.PIPE,**kw).stdout
for i in range(5):
 if Path('.git/index.lock').exists(): time.sleep(20)
 head=git('rev-parse','HEAD').strip().decode()
 existing=git('show',f'{head}:{path}')
 if b'### Off-feed edges round 79' in existing:
  print('Entry already in HEAD'); break
 git('read-tree',head)
 blob=git('hash-object','-w','--stdin',input=existing+entry).strip().decode()
 git('update-index','--add','--cacheinfo',f'100644,{blob},{path}')
 try:
  print(git('commit','-m','offfeed r79: append scoreboard entry').decode());break
 except subprocess.CalledProcessError:
  if i==4: raise
  time.sleep(2)
