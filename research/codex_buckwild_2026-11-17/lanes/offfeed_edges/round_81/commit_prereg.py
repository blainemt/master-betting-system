import os,subprocess,time
from pathlib import Path
os.chdir('/workspace/master-betting')
env=os.environ.copy();env['GIT_INDEX_FILE']='/tmp/offfeed_r81_prereg_atomic.index'
def g(*a,input=None):return subprocess.run(['git',*a],env=env,input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout.decode().strip()
paths=['research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_81/COACH_PROMPTS.md','research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_81/PREREG.md']
for i in range(20):
 if Path('.git/index.lock').exists():time.sleep(20)
 head=g('rev-parse','HEAD');g('read-tree',head);g('add','--',*paths);tree=g('write-tree');new=g('commit-tree',tree,'-p',head,'-m','offfeed round 81: freeze shot-classification diagnostic')
 try:
  g('update-ref','HEAD',new,head);print(new,flush=True);break
 except subprocess.CalledProcessError:time.sleep(1)
else:raise SystemExit('could not update HEAD')
