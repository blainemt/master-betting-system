#!/usr/bin/env python3
from pathlib import Path
import hashlib, json, subprocess
import numpy as np
from scipy.stats import false_discovery_control
p=Path(__file__).resolve().parent
r=json.loads((p/'results.json').read_text())
prereg_path=str((p/'PREREG.md').relative_to(Path.cwd()))
assert subprocess.check_output(['git','show',r['prereg_commit']+':'+prereg_path])==(p/'PREREG.md').read_bytes()
for f,h in r['source_sha256'].items(): assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==h
comparisons=list(r['comparisons'].values()); assert len(comparisons)==10
pvals=[x['splits']['pooled']['p'] for x in comparisons]+[1.0]*10
bh=false_discovery_control(pvals,method='bh');by=false_discovery_control(pvals,method='by')
for i,x in enumerate(comparisons):
 assert np.isclose(x['q_bh'],bh[i]) and np.isclose(x['q_by'],by[i])
 a=x['splits']['2024-25'];b=x['splits']['2025-26'];c=x['splits']['pooled']
 assert a['n']+b['n']==c['n']
 assert np.isclose((a['n']*a['gain']+b['n']*b['gain'])/c['n'],c['gain'])
 assert np.isclose(c['baseline_ll']-c['challenger_ll'],c['gain'])
 assert not x['lead']
result={'prereg_commit_verified':True,'source_hashes_verified':True,'ten_comparisons':True,'pooled_arithmetic_verified':True,'bh_by_verified':True,'independent_refit':False,'independent_data_reconstruction':False,'holdout_accessed':False}
(p/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
