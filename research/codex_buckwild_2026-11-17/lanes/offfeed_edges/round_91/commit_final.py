"""Commit only this round plus a scoreboard append, retrying atomic HEAD races."""
import os,subprocess
from pathlib import Path
root=Path('/workspace/master-betting');os.chdir(root)
roundpath=Path('research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_91')
scorepath='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
files=['COACH_PROMPTS.md','PREREG.md','REPORT.md','IDEAS_AND_CLAIM.md','SCOREBOARD_ENTRY.md','study.py','results.json','verify.py','verification.json','refresh_status.py','results/STATUS.md','credit_balance.py','credit_balance.json','fc_balance_cache.json','repair_git.py','commit_final.py']
section='''\n### Off-feed round 91 — NHL player shots, paper only\n\nExposed 2025–26, 6,060 skater appearances / 180 games: prior-opponent shot allowance adjustment minus baseline log-loss gain −.000032 (2+) and −.000128 (3+), both 95% game intervals include zero; reverse direction worsened both (BY .0174). No matched executable native ask, price ROI or promotion. Prior forward-paper sport/market log loss, calibration, fee ROI, +1¢ stress and 750x counts: [round scoreboard](lanes/offfeed_edges/round_91/SCOREBOARD_ENTRY.md).\n'''
def git(*args,input=None,env=None):return subprocess.run(['git',*args],input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,env=env).stdout
idx='/tmp/offfeed_round91_final_atomic.index';env=dict(os.environ,GIT_INDEX_FILE=idx)
for attempt in range(30):
 head=git('rev-parse','HEAD').decode().strip();git('read-tree',head,env=env)
 updates=[]
 for name in files:
  p=roundpath/name
  data=p.read_bytes();sha=git('hash-object','-w','--stdin',input=data).decode().strip()
  updates.append(f'100644 {sha}\t{p}\0'.encode())
 old=git('show',head+':'+scorepath)
 if section.encode() not in old:
  sha=git('hash-object','-w','--stdin',input=old+section.encode()).decode().strip()
  updates.append(f'100644 {sha}\t{scorepath}\0'.encode())
 git('update-index','-z','--index-info',input=b''.join(updates),env=env)
 tree=git('write-tree',env=env).decode().strip();commit=git('commit-tree',tree,'-p',head,'-m','Report off-feed NHL opportunity replay round 91').decode().strip()
 r=subprocess.run(['git','update-ref','HEAD',commit,head],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 if r.returncode==0:
  fd=os.open(scorepath,os.O_WRONLY|os.O_APPEND);os.write(fd,section.encode());os.close(fd)
  print('commit',commit,'parent',head,'attempt',attempt+1);break
else:raise RuntimeError('Unable to update HEAD after 30 races')
