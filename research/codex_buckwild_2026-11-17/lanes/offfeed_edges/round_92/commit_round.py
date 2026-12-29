"""Atomically commit only specified round paths onto the current HEAD."""
import os,sys,subprocess,time
from pathlib import Path
os.chdir('/workspace/master-betting')
base=Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_92')
msg=sys.argv[1]; files=sys.argv[2:]
env=dict(os.environ,GIT_INDEX_FILE='/tmp/offfeed_r92_atomic_%d.index'%os.getpid())
def git(*args,input=None):
 return subprocess.run(['git',*args],input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,env=env).stdout
for attempt in range(50):
 head=git('rev-parse','HEAD').decode().strip();git('read-tree',head)
 changes=[]
 for file in files:
  path=base/file
  if not path.is_file():raise RuntimeError('missing '+str(path))
  sha=git('hash-object','-w','--stdin',input=path.read_bytes()).decode().strip()
  changes.append(f'100644 {sha}\t{path}\0'.encode())
 git('update-index','-z','--index-info',input=b''.join(changes))
 tree=git('write-tree').decode().strip();commit=git('commit-tree',tree,'-p',head,'-m',msg).decode().strip()
 r=subprocess.run(['git','update-ref','HEAD',commit,head],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 if r.returncode==0:
  print('commit',commit,'parent',head);break
 time.sleep(.3)
else:raise RuntimeError('HEAD race')
