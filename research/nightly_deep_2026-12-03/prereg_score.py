import json,gzip,sys
from pathlib import Path
import numpy as np
from scipy.special import expit,logit
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;sys.path.insert(0,str(R))
from engine.alt_ladder import cal_prob
P=json.loads((R/'data/engine/alt_ladder_v1.json').read_text());data=json.loads((O/'ticket_results.json').read_text());rng=np.random.default_rng(20261201)
def score(rows):
 if not rows:return None
 groups=sorted({r['game'] for r in rows});out={}
 for comp in ('production','ask'):
  z=[]
  for g in groups:
   a=[r for r in rows if r['game']==g];y=np.array([r['y'] for r in a]);p=np.array([r['candidate'] for r in a]);q=np.array([r[comp] for r in a]);pc=np.clip(p,.001,.999);qc=np.clip(q,.001,.999);z.append([len(a),sum((p-y)**2-(q-y)**2),sum(-y*np.log(pc/qc)-(1-y)*np.log((1-pc)/(1-qc)))])
  z=np.array(z);v=z.sum(0);ci=None
  if len(z)>1:
   b=z[rng.integers(0,len(z),(10000,len(z)))].sum(1);ci=np.quantile(b[:,1:]/b[:,0,None],[.025,.975],axis=0).T.tolist()
  out[comp]={'n':int(v[0]),'games':len(groups),'brier':v[1]/v[0],'ll':v[2]/v[0],'game_ci95':ci}
 return out
results={}
for day in ('2026-11-29','2026-11-30','2026-12-01','2026-12-02'):
 for vers in (('',) if day in ('2026-12-01','2026-12-02') else ('','_v2')):
  path=R/f'research/nightly_deep_{day}/frozen_refits{vers}.json';f=json.loads(path.read_text())['fits'];rows=[]
  for r in data['graded']:
   if r['sport']!='nba' or r['raw_p']<.95:continue
   fit=f['nba|high_prop'];q=float(expit(fit['intercept']+fit['slope']*logit(np.clip(r['ask'],.001,.999))));rows.append({**r,'candidate':q})
  results[day+(' v2' if vers else ' v1')]={'nba_high_prop_ticket_associated_diagnostic':score(rows),'other_cells':'No independently timestamped eligible ticket sides located','gate':'Dec 2 ticket sensitivity only; exact leg quote observation time and config custody not established. 30 dates / 100 games unmet. No promotion.'}
out={'sets':results,'nov29_eligible_paper_results_source':'research/nightly_deep_2026-11-30/score_results.json','ticket_cohort_warning':'Dec 2 ticket receipts have no independently authenticated individual ask observation timestamps or immutable probability custody. NBA high-prop ticket sides are sensitivity only and kept separate from paper and shadow cohorts.','multiplicity':'Nov29/30 each has 12 one-sided tests; Dec1 has 24. Missing tests p=1; primary date-based tests unavailable. Set corrections are as preregistered; support gate fails.'};(O/'prereg_results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
