"""Restore paths unintentionally reverted by stale-index prereg commit; preserve later commits."""
import os, subprocess, tempfile
BAD='75460f018'; parent=BAD+'^'
def run(*a, input=None, env=None, check=True):
 return subprocess.run(['git',*a], input=input, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, check=check).stdout
def entry(ref,path):
 out=run('ls-tree','-z',ref,'--',path)
 if not out:return None
 meta,_=out.split(b'\t',1); mode,typ,sha=meta.split();return (mode.decode(),sha.decode())
def content(ent): return run('cat-file','blob',ent[1]) if ent else b''
changes=run('diff-tree','--no-commit-id','--name-status','-r',BAD).decode().splitlines()
paths=[s.split('\t',1)[1] for s in changes if not s.startswith('A\t')]
idx='/tmp/offfeed_round91_repair.index';env=dict(os.environ,GIT_INDEX_FILE=idx)
for attempt in range(20):
 head=run('rev-parse','HEAD').decode().strip();run('read-tree',head,env=env)
 updates=[]
 for path in paths:
  old=entry(parent,path); bad=entry(BAD,path);cur=entry(head,path)
  if cur==old:continue
  if cur==bad:new=old
  else:
   if not (old and bad and cur):raise RuntimeError('Concurrent structural edit, manual merge needed: '+path)
   with tempfile.TemporaryDirectory(prefix='of91_merge_') as d:
    files=[]
    for name,ent in [('current',cur),('base',bad),('restore',old)]:
     p=os.path.join(d,name);open(p,'wb').write(content(ent));files.append(p)
    z=subprocess.run(['git','merge-file','-p',*files],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if z.returncode:raise RuntimeError('Concurrent content conflict: '+path)
    sha=run('hash-object','-w','--stdin',input=z.stdout).decode().strip();new=(cur[0],sha)
  if new:updates.append(f'{new[0]} {new[1]}\t{path}\0'.encode())
  else:updates.append(f'0 {"0"*40}\t{path}\0'.encode())
 if updates:run('update-index','-z','--index-info',input=b''.join(updates),env=env)
 tree=run('write-tree',env=env).decode().strip()
 commit=run('commit-tree',tree,'-p',head,'-m','Restore unrelated paths after stale private-index race').decode().strip()
 result=subprocess.run(['git','update-ref','HEAD',commit,head],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 if result.returncode==0:
  print('repair',commit,'restored_paths',len(updates),'parent',head);break
else: raise RuntimeError('HEAD kept moving; restoration not committed')
