#!/usr/bin/env python3
"""Verify deterministic replay and reported multiple-test arithmetic; does not re-audit source availability."""
import json, math, subprocess
from pathlib import Path
p=Path(__file__).resolve().parent
r=json.loads((p/'results.json').read_text()); old=json.loads((p/'results_first.json').read_text())
def compare(a,b,path='root'):
 if isinstance(a,dict):
  assert a.keys()==b.keys(),path
  for k in a:compare(a[k],b[k],path+'.'+k)
 elif isinstance(a,list):
  assert len(a)==len(b),path
  for i,(x,y) in enumerate(zip(a,b)):compare(x,y,path+f'[{i}]')
 elif isinstance(a,(int,float)) and not isinstance(a,bool):
  assert math.isclose(a,b,rel_tol=1e-7,abs_tol=1e-9),(path,a,b)
 else:assert a==b,(path,a,b)
compare(r,old)
ps=[x['p_two_sided'] for x in r['tests']]+[1]*5
order=sorted(range(10),key=lambda i:ps[i]);q=[None]*10;v=1
for rank in range(10,0,-1):
 i=order[rank-1];v=min(v,ps[i]*10/rank);q[i]=v
for i,x in enumerate(r['tests']):
 assert math.isclose(x['q_bh'],q[i],abs_tol=1e-12)
 assert math.isclose(x['q_by'],min(1,q[i]*sum(1/j for j in range(1,11))),abs_tol=1e-12)
 gains=x['seasons'];n1=gains['2024']['metrics']['n'];n2=gains['2025']['metrics']['n']
 assert math.isclose(x['pooled_gain'],(gains['2024']['gain']*n1+gains['2025']['gain']*n2)/(n1+n2),abs_tol=1e-12)
prereg=subprocess.check_output(['git','show','68f55d080:'+str((p/'PREREG.md').relative_to(Path('/workspace/master-betting')))],text=True)
assert prereg==(p/'PREREG.md').read_text()
oldpath='research/codex_buckwild_2026-11-17/lanes/quirky_edges/round_134/results.json'
status=subprocess.check_output(['git','status','--short','--',oldpath],text=True)
assert not status,status
out={'pass':True,'checked':'two deterministic replays agree; fixed prereg commit; BH/BY; sample weighted seasonal pooling; round 134 result restored to index','limits':'Same implementation repeated; source rows, historical availability and CIs are not independently reconstructed.'}
(p/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
