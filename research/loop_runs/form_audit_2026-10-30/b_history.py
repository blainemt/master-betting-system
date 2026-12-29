"""Auxiliary historical actual-strike replay. C1 is research, never a live comparator."""
import json,pickle,copy
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from scipy.special import logit,expit
from b_run import OUT,ROOT,ST,VAR,GROUPS,fit_weights,binary,score


def main():
 data=pickle.loads((OUT/'B_inputs.pkl').read_bytes());train=data['train'];lookup={(r['event'],r['pid']):r for r in train};rows=[];ex=Counter();sources={}
 for j,stat in enumerate(ST):
  path=ROOT/f'data/projection_cache/nba_{stat}_scored.pkl'
  if not path.exists():
   sources[stat]=dict(status='no retained historical C1 panel; actual PRA primary saved contracts are evaluated separately');continue
  d=pd.read_pickle(path)
  sources[stat]=dict(rows=len(d),dates=[str(d.date.min()),str(d.date.max())],source=str(path.relative_to(ROOT)))
  for rr in d.itertuples():
   key=(str(rr.gid),str(rr.pid));f=lookup.get(key)
   if not f:ex['no_prior_history']+=1;continue
   # Coefficients shipped after December2025 are never evaluated on earlier games.
   if f['date']<'2026-01-01':ex['pre2026_training_only']+=1;continue
   if not np.isfinite(rr.C1) or not 0<rr.C1<1:ex['invalid_retained_C1']+=1;continue
   if float(rr.actual)==float(rr.line):ex['integer_push']+=1;continue
   x=copy.deepcopy(f['x']);vals=f['prior_values'][j];x[j][19]=(sum(v>rr.line for v in vals)+2)/(len(vals)+4)-binary(f['mu'][j],rr.line,j)
   rows.append(dict(id=f'history:{rr.gid}:{rr.pid}:{stat}:{rr.line}',event=str(rr.gid),pid=str(rr.pid),slate=f['date'],cut=f['date'],j=j,stat=stat,side='over',p=float(rr.C1),model_incumbent=float(rr.C1),y=int(rr.actual>rr.line),line=float(rr.line),mu=f['mu'],x=x,prior_date=f['prior_date'],candidate={}))
 params=fit_weights(train,sorted({r['cut'][:7]+'-01' for r in rows}));print('historical contracts',len(rows),flush=True)
 for r in rows:
  cut=r['cut'][:7]+'-01';j=r['j'];mu=r['mu'][j];a=binary(mu,r['line'],j)
  assert params[cut]['last_train']<cut and r['prior_date']<r['cut']
  for v in VAR:
   cols=list(range(20)) if v=='combined' else GROUPS[v];delta=float(np.clip(np.dot(np.array(r['x'][j])[cols],params[cut]['weights'][v][j]),-.3,.3));b=binary(mu*(1+delta),r['line'],j)
   r['candidate'][v]=float(expit(logit(r['p'])+logit(b)-logit(a)))
 results={}
 for v in VAR:
  panels={}
  for stat in ST:
   affected=[r for r in rows if r['stat']==stat and abs(r['candidate'][v]-r['model_incumbent'])>1e-10]
   if not affected:continue
   panels['More_'+stat]=score(affected,v)
   less=[dict(r,side='under',y=1-r['y'],model_incumbent=1-r['model_incumbent'],candidate={v:1-r['candidate'][v]}) for r in affected]
   panels['Less_'+stat]=score(less,v)
  results[v]=panels;print('history scored',v,flush=True)
 (OUT/'B_history_results.json').write_text(json.dumps(dict(comparator='Retained projection_v4 C1 research forecast; NOT served production incumbent. Existing non-blind primary-season panels, not independent confirmation. Historical contract capture timestamps not retained here.',sources=sources,exclusions=dict(ex),n=len(rows),games=len({r['event'] for r in rows}),dates=len({r['slate'] for r in rows}),features=results),indent=2))
 (OUT/'B_history_parameters.json').write_text(json.dumps(params,indent=1))
if __name__=='__main__':main()
