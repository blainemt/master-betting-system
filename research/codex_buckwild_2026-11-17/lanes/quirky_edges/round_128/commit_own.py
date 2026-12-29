#!/usr/bin/env python3
"""Commit only named round files via git trees; preserve the shared index."""
from pathlib import Path
import subprocess,sys,time
root=Path('/workspace/master-betting');base='research/codex_buckwild_2026-11-17/lanes/quirky_edges/round_128/'
def git(*a,input=None):return subprocess.run(['git',*a],cwd=root,input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
def tree_edit(tree,changes):
 e={}
 for row in (git('ls-tree','-z',tree) if tree else b'').split(b'\0'):
  if row:
   meta,name=row.split(b'\t',1);e[name]=meta
 groups={}
 for path,oid in changes.items():
  name,_,rest=path.partition(b'/');groups.setdefault(name,{})[rest]=oid
 for name,sub in groups.items():
  if b'' in sub:e[name]=b'100644 blob '+sub[b'']
  else:
   old=e.get(name,b'').split(); child=old[2].decode() if len(old)==3 and old[1]==b'tree' else None
   e[name]=b'040000 tree '+tree_edit(child,sub).encode()
 return git('mktree','-z',input=b''.join(meta+b'\t'+name+b'\0' for name,meta in e.items())).strip().decode()
changes={(base+n).encode():git('hash-object','-w','--',base+n).strip() for n in sys.argv[2:]}
for _ in range(100):
 head=git('rev-parse','HEAD').strip().decode();tree=tree_edit(head,changes);commit=git('commit-tree',tree,'-p',head,input=(sys.argv[1]+'\n').encode()).strip().decode()
 p=subprocess.run(['git','update-ref','-m',sys.argv[1],'HEAD',commit,head],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 if p.returncode==0:print(commit);break
 time.sleep(.2)
else:raise SystemExit('Concurrent HEAD updates prevented commit')
