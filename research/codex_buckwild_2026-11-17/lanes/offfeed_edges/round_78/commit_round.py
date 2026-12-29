"""Commit only specified round files on current HEAD, with CAS for other lanes."""
import os, pathlib, subprocess, sys, time
os.chdir('/workspace/master-betting')
d=pathlib.Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_78')
env=os.environ.copy();env['GIT_INDEX_FILE']='/tmp/offfeed78_cas_private.index'
def git(*args,check=True):return subprocess.run(['git',*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,check=check)
ref=git('symbolic-ref','-q','HEAD').stdout.decode().strip(); assert ref.startswith('refs/heads/')
for attempt in range(20):
 head=git('rev-parse',ref).stdout.decode().strip();git('read-tree',head)
 git('add','--',*[str(d/p) for p in sys.argv[2:]])
 tree=git('write-tree').stdout.decode().strip(); commit=git('commit-tree',tree,'-p',head,'-m',sys.argv[1]).stdout.decode().strip()
 result=git('update-ref','-m','commit: offfeed round 78',ref,commit,head,check=False)
 if result.returncode==0:print(commit);break
 time.sleep(2)
else:raise SystemExit('HEAD changed repeatedly; commit failed')
