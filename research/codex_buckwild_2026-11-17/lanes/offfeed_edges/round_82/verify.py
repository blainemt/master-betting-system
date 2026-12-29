#!/usr/bin/env python3
"""Verify prereg ancestry, recorded source hashes and internal summary arithmetic."""
import hashlib,json,subprocess
from pathlib import Path
p=Path(__file__).resolve().parent
d=json.loads((p/'results.json').read_text())
checks={}
for name,digest in d['source_sha256'].items():
 h=hashlib.sha256()
 with open(name,'rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 checks['hash '+name]=h.hexdigest()==digest
checks['prereg_is_ancestor']=subprocess.run(['git','merge-base','--is-ancestor',d['prereg_commit'],'HEAD']).returncode==0
for floor,obj in d['predictive'].items():
 a=obj['splits']; pooled=a['pooled']; n=sum(a[x]['n'] for x in ('2024-25','2025-26'))
 checks[f'{floor} count']=n==pooled['n']
 for col in ['hit','baseline_mean','challenger_mean','baseline_ll','challenger_ll','baseline_brier','challenger_brier','gain']:
  w=sum(a[x][col]*a[x]['n'] for x in ('2024-25','2025-26'))/n
  checks[f'{floor} weighted {col}']=abs(w-pooled[col])<1e-12
 checks[f'{floor} gain arithmetic']=abs(pooled['baseline_ll']-pooled['challenger_ll']-pooled['gain'])<1e-12
checks['BY floor']=all(0<=v['by_q']<=1 for v in d['predictive'].values())
(p/'verification.json').write_text(json.dumps({'all_pass':all(checks.values()),'checks':checks,'limitations':'Does not reconstruct histories, refit, replicate bootstrap, or verify crew publication, native prices, depth, outcomes or execution.'},indent=2)+'\n')
print('verification',all(checks.values()),'checks',len(checks))
assert all(checks.values())
