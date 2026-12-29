import os, subprocess, time
from pathlib import Path
os.chdir('/workspace/master-betting')
e=os.environ.copy(); e['GIT_INDEX_FILE']='/tmp/offfeed87-prereg-cas.index'
r='research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_87/'
def g(*a): return subprocess.run(['git',*a],env=e,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout.decode().strip()
for _ in range(30):
 if Path('.git/index.lock').exists(): time.sleep(20); continue
 head=g('rev-parse','HEAD'); g('read-tree',head); g('add','-f','--',r+'COACH_PROMPTS.md',r+'PREREG.md'); tree=g('write-tree')
 new=g('commit-tree',tree,'-p',head,'-m','offfeed r87: preregister receipt-timed research prototype')
 try:
  g('update-ref','HEAD',new,head); print(new,flush=True); break
 except subprocess.CalledProcessError: time.sleep(1)
else: raise SystemExit('HEAD contention; no prereg commit')
