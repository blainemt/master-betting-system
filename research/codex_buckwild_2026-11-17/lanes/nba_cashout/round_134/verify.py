from pathlib import Path
import hashlib,json,subprocess
import numpy as np
import pandas as pd
p=Path(__file__).resolve().parent
root=p.parents[4]
src=p.parent.parent/'nba_microstructure'/'round_133'/'predictions.csv.gz'
d=pd.read_csv(src,dtype={'gid':str,'date_p':str,'name':str,'split':str,'cell':str})
r=json.loads((p/'results.json').read_text())
checks={}
checks['hash']=hashlib.sha256(src.read_bytes()).hexdigest()==r['source_sha256']
checks['row_pair_count']=len(d)==4*r['pairs']==36644
raw=d.set_index(['gid','date_p','name','split','cell'])
for item,state,winning,losing in zip(r['results'],['over','under'],['OO','UO'],['OU','UU']):
 a=raw.xs(winning,level='cell');b=raw.xs(losing,level='cell')
 assert a.index.equals(b.index)
 sel=(a.y+b.y)==1;y=a.loc[sel,'y'].to_numpy();q=a.loc[sel,'q'].to_numpy();three=a.loc[sel,'p'].to_numpy()
 jj=raw.xs('OO',level='cell').loc[sel,'challenger'].to_numpy()
 candidate=jj/three if state=='over' else (q-jj)/(1-three)
 def score(x): return np.mean(-(y*np.log(x)+(1-y)*np.log1p(-x)))
 checks[state+'_count']=int(sel.sum())==item['n']
 checks[state+'_gain']=bool(np.isclose(score(q)-score(candidate),item['gain'],atol=1e-12))
 checks[state+'_hit']=bool(np.isclose(y.mean(),item['conditional']['hit'],atol=1e-12))
 checks[state+'_brier']=bool(np.isclose(np.mean((y-candidate)**2),item['conditional']['brier'],atol=1e-12))
checks['prereg_matches_commit']=subprocess.check_output(['git','show','0ccfe51b5:research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_134/PREREG.md'],cwd=root)==(p/'PREREG.md').read_bytes()
checks['family_two_economic_unrun']=r['family_slots']==4 and r['economic_tests_run']==0 and r['predictive_tests_run']==2
(p/'verification.json').write_text(json.dumps({'checks':checks,'all_passed':all(checks.values()),'limitations':'Reconciles scores independently; does not authenticate source data, predictions, bootstrap draws, finality, timestamps or execution.'},indent=2)+'\n')
print(json.dumps(checks,indent=2));assert all(checks.values())
