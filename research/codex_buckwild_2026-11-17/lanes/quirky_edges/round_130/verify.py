#!/usr/bin/env python3
from pathlib import Path
import json, hashlib, subprocess
import numpy as np
from scipy.stats import false_discovery_control
P=Path(__file__).resolve().parent
x=json.loads((P/'results.json').read_text()); rel=str((P/'PREREG.md').relative_to(Path.cwd()))
assert subprocess.check_output(['git','show',x['prereg_commit']+':'+rel])==(P/'PREREG.md').read_bytes()
assert set(x['source_sha256'])=={f'research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50/game_logs_{s}.parquet' for s in ['2023-24','2024-25','2025-26']}
for p,h in x['source_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
v=list(x['comparisons'].values());ps=[a['splits']['pooled']['p'] for a in v]+[1.]*5
bh=false_discovery_control(ps,method='bh'); by=false_discovery_control(ps,method='by')
for i,a in enumerate(v):
 assert np.isclose(a['q_bh'],bh[i]) and np.isclose(a['q_by'],by[i])
 s=a['splits']; assert s['pooled']['n']==s['2024-25']['n']+s['2025-26']['n']
 for t in s.values():
  assert np.isclose(t['gain'],t['baseline_ll']-t['challenger_ll'])
  assert 0<=t['hit']<=t['appearance_rate']<=1 and t['ci95'][0]<t['ci95'][1]
 assert a['lead']==bool(all(s[k]['players']>=100 and s[k]['dates']>=30 and s[k]['gain']>0 for k in ['2024-25','2025-26']) and s['pooled']['ci95'][0]>0 and by[i]<.1)
assert x['counts']['candidates']==v[0]['train_n']+v[0]['splits']['pooled']['n']
out={'prereg_commit_matches':True,'all_three_source_hashes_match':True,'bh_by_recalculated':True,'weighted_counts_and_gain_arithmetic':True,'lead_gate_recalculated':True,'scope':'Arithmetic and source-hash audit only; not an independent data reconstruction, fit, roster audit, or contract-settlement check.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
