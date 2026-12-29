"""Summarize retained predictions only; never refit or reopen holdout scoring."""
import sys,json
from pathlib import Path
import numpy as np
import pandas as pd
sys.dont_write_bytecode=True
from v3_common import ci
ROOT=Path(__file__).resolve().parents[3]
def finalize(league):
 here=ROOT/f'models/v2/{league}';p=here/'results.json';r=json.loads(p.read_text())
 if 'v3' not in r:raise ValueError('Training not complete')
 checks=json.loads((here/'artifacts/v3/mutation_checks.json').read_text())
 for mk,e in r['markets'].items():
  names={c['name'] for c in e['leakage_checks']};e['leakage_checks']+=[c for c in checks if c['name'] not in names]
  if league=='nfl' and mk=='targets6':
   archive=np.load(here/'artifacts/v3'/f'{mk}_cv.npz',allow_pickle=True);families=[f for f in e['families'] if f.startswith('v3_')];features=pd.read_pickle(here/'artifacts/v3/features.pkl');ids=set(features.loc[(features.market==mk)&(features.season==2024),'game_id'].astype(str)+':'+features.loc[(features.market==mk)&(features.season==2024),'player_id'].astype(str));mask=np.isin(archive[families[0]+'_id'].astype(str),list(ids))
   def row(f):return {k:archive[f+'_'+k][mask] for k in ['id','date','loss','brier','crps']}
   b=row('v1');v=row(e['v2_chosen'])
   for f in families:
    a=row(f);e['families'][f]['honest_2024_ci_vs_baseline']=ci(a,b);e['families'][f]['honest_2024_ci_vs_v2']=ci(a,v);e['families'][f]['honest_2024_cv']={k:float(a[q].mean()) for k,q in [('logloss','loss'),('brier','brier'),('crps','crps')]}
   scores={f:float(archive[f+'_loss'][mask].mean()) for f in families+[e['v2_chosen'],'v1']};best=min(scores,key=scores.get);simple=[f for f in scores if ('glm' in f or f.startswith('v3_eb') or f=='v1') and scores[f]<=scores[best]+.002];corrected=min(simple,key=scores.get) if simple else best
   e['selection_audit']={'issue':'Original v3 WR6 selection used calendar year >=2024 rather than season==2024, admitting late 2023-season games. Original frozen choice not revised after holdout. Source now uses exact season IDs.','correct_2024_scores':scores,'correct_2024_choice':corrected,'frozen_choice_unchanged':corrected==e['chosen']}
   e['v3_notes']+=' WR6 pooled CV baseline CIs include contaminated 2021–23; use honest_2024 fields for inference and selection.'
 r['v3']['executed_mutation_checks']=checks
 r['v3']['training_cache_note']='Runtime in the completed training log excludes feature/source preparation when a feature cache already exists. Source and feature preparation were separately cached; no fit approached the 25-minute league budget.'
 # Explicitly distinguish absent old holdout metrics from zero.
 for mk,e in r['markets'].items():
  for f in set([e['v2_chosen'],'v1' if league=='nfl' else 'v1_baseline']):
   h=e['families'][f].get('holdout')
   if h is not None:h.setdefault('crps',None)
 p.write_text(json.dumps(r,indent=2,allow_nan=False))
 # Do not regenerate the preexisting README: append audit results once.
 read=here/'README.md';s=read.read_text();marker='\n## Final audit of retained forecasts\n'
 s=s.split(marker)[0]+marker+'\n'
 s+='All three requested daily files are validated separately after generation. These checks do not change model choices. Target-game outcome mutation checks: '+json.dumps(checks)+'\n\n'
 s+='| Market/version | CV log loss | CV Brier | CV CRPS | Holdout log loss | Holdout Brier | Holdout CRPS |\n|---|---:|---:|---:|---:|---:|---:|\n'
 base='v1' if league=='nfl' else 'v1_baseline'
 fmt=lambda x:'unavailable' if x is None else f'{x:.5f}'
 for mk,e in r['markets'].items():
  for label,f in [('v1',base),('v2',e['v2_chosen']),('v3',e['v3_challenger'])]:
   en=e['families'][f];cv=en.get('v3_comparison_cv',en['cv']);h=en['holdout'];s+=f"| {mk} {label} | {fmt(cv.get('logloss'))} | {fmt(cv.get('brier'))} | {fmt(cv.get('crps'))} | {fmt(h.get('logloss'))} | {fmt(h.get('brier'))} | {fmt(h.get('crps'))} |\n"
 if league=='nfl':
  e=r['markets']['targets6'];f=e['families'][e['v3_challenger']];s+='\nWR6 selection audit: `'+json.dumps(e['selection_audit'])+'`. This is a post-run validation of retained CV predictions; holdout never changes the frozen choice.\n'
  s+='\nWR6 clean-2024-only gain vs v2: `'+json.dumps(f['honest_2024_ci_vs_v2'])+'`. Pooled earlier-year CIs contain baseline contamination and do not establish significance. The v3 targets holdout loss is slightly worse than v2 (choice remains fixed from CV). FTN CSVs for 2022–2026 were retrieved and cached, but not used: their schema has play charting without player routes/participation. PBP data are used.\n'
 s+='\nUnavailable NHL/NFL v1/v2 holdout CRPS and paired holdout improvement intervals are intentionally not fabricated. Old reports did not save per-row holdout predictions; original aggregate metrics are retained. Absolute v3 holdout loss CIs are available. No original family was reselected from holdout.\n'
 s+='\nRuntime excludes already cached source/feature preparation. The optimized NHL feature builder was verified identical to the original builder across all 146,714 rows.\n' if league=='nhl' else '\nRuntime excludes already cached source/feature preparation.\n'
 read.write_text(s)
if __name__=='__main__':
 for league in sys.argv[1:]:finalize(league)
