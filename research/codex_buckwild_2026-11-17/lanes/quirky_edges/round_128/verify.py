#!/usr/bin/env python3
"""Arithmetic and provenance verification; this is not an independent model refit."""
import json,hashlib,subprocess
from pathlib import Path
import numpy as np
from scipy.stats import false_discovery_control
P=Path(__file__).resolve().parent
j=json.loads((P/'results.json').read_text())
committed=subprocess.check_output(['git','show',j['prereg_commit']+':'+str((P/'PREREG.md').relative_to(Path.cwd()))])
assert committed==(P/'PREREG.md').read_bytes()
for filename,expected in j['source_sha256'].items(): assert hashlib.sha256(Path(filename).read_bytes()).hexdigest()==expected
comparisons=list(j['comparisons'].values()); ps=[]
for v in comparisons:
 s=v['splits']; a=s['2024-25']; b=s['2025-26']; p=s['pooled']
 assert a['n']+b['n']==p['n']
 for key in ['gain','baseline_ll','challenger_ll','baseline_brier','challenger_brier','hit','baseline_mean','challenger_mean']:
  assert abs((a[key]*a['n']+b[key]*b['n'])/p['n']-p[key]) < 1e-12
 assert abs(p['baseline_ll']-p['challenger_ll']-p['gain']) < 1e-12
 ps.append(p['p'])
for method in ('bh','by'):
 q=false_discovery_control(ps+[1]*10,method=method)
 assert all(abs(float(q[i])-v['q_'+method])<1e-12 for i,v in enumerate(comparisons))
out={'status':'pass','checks':['committed prereg matches working file','source hashes','weighted season/pooled means','loss gain arithmetic','20-slot BH/BY recomputation'], 'limitation':'No independent reconstruction of game histories, model fits, bootstrap draws or source box-score truth.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out))
