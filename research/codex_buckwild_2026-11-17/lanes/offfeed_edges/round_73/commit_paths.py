"""Commit round files with a private index and compare-and-swap HEAD."""
import os, subprocess, sys, time
from pathlib import Path
os.chdir('/workspace/master-betting')
base='research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_73/'
paths=[base+p for p in sys.argv[2:]]
assert paths and all(Path(p).is_file() and '..' not in p for p in paths)
env=os.environ.copy(); env['GIT_INDEX_FILE']=f'/tmp/offfeed_r73_{os.getpid()}.index'
def g(*a): return subprocess.check_output(['git',*a],env=env,text=True).strip()
for _ in range(30):
 if Path('.git/index.lock').exists(): time.sleep(20); continue
 head=g('rev-parse','HEAD'); g('read-tree',head); g('add','--',*paths); tree=g('write-tree')
 changed=set(g('diff','--name-only',head,tree).splitlines())
 if not changed: print('No changes'); break
 if not changed.issubset(paths): raise RuntimeError(f'unexpected changes {changed-set(paths)}')
 commit=g('commit-tree',tree,'-p',head,'-m',sys.argv[1])
 r=subprocess.run(['git','update-ref','HEAD',commit,head],capture_output=True,text=True)
 if r.returncode==0: print(commit); break
else: raise RuntimeError('HEAD changed repeatedly or index remained locked')
