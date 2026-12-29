#!/usr/bin/env python3
"""Independent result-level accounting checks; does not re-fit or read holdouts."""
import hashlib,json,subprocess
from pathlib import Path
import numpy as np
from scipy.stats import false_discovery_control
root=Path('/workspace/master-betting');out=root/'research/codex_buckwild_2026-11-17/lanes/quirky_edges/round_133'
r=json.loads((out/'results.json').read_text())
ps=np.array([x['p_two_sided'] for x in r['tests']]+[1.]*5)
checks={}
checks['test_family_ten']=len(ps)==10
for method in ('bh','by'):
 q=false_discovery_control(ps,method=method)
 checks['independent_'+method]=all(abs(q[i]-t['q_'+method])<1e-12 for i,t in enumerate(r['tests']))
checks['source_hashes']=all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in r['sources'].items())
checks['validation_n']=sum(r['seasons'][str(s)]['baseline']['n'] for s in (2024,2025))==r['counts']['validation']
checks['season_weighted_gains']=all(abs(sum(t['seasons'][str(s)]['gain']*r['seasons'][str(s)]['baseline']['n'] for s in (2024,2025))/r['counts']['validation']-t['pooled_gain'])<1e-12 for t in r['tests'])
checks['gain_and_log_loss']=all(abs(t['seasons'][str(s)]['gain']-(r['seasons'][str(s)]['baseline']['log_loss']-t['seasons'][str(s)]['metrics']['log_loss']))<1e-12 for t in r['tests'] for s in (2024,2025))
checks['stress_n_equal']=all(t['book_price_conversion_descriptive']['converted_close']['n']==t['book_price_conversion_descriptive']['plus_1c']['n'] for t in r['tests'])
old='research/codex_buckwild_2026-11-17/lanes/quirky_edges/round_132/results.json'
checks['previous_results_restored_to_commit']=subprocess.run(['git','diff','--quiet','512954585','--',old],cwd=root).returncode==0
checks['source_output_path']=str(out) in (out/'study.py').read_text() or "quirky_edges/round_133'" in (out/'study.py').read_text()
(out/'verification.json').write_text(json.dumps({'checks':checks,'note':'Result-accounting and source-byte checks only; this does not independently reconstruct input rows, verify as-of prices or validate the model.'},indent=2)+'\n')
print(json.dumps(checks,indent=2))
if not all(checks.values()):raise SystemExit(1)
