"""One-look NFL confirmation of globally selected positive incremental probes.
The season was examined in earlier research: this is a new frozen experiment,
not a claim that the underlying season is virgin data. Never re-tune on it.
"""
import sys,json,pickle
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from models.angles.harness import ROOT,feature,bootstrap,loss

def fit(p,y,X):
 o=np.log(p/(1-p));X=np.column_stack([np.ones(len(X)),X])
 return minimize(lambda b:np.mean(np.logaddexp(0,o+X@b)-y*(o+X@b))+.01*np.sum(b*b),np.zeros(X.shape[1]),method='BFGS').x

def run():
 path=ROOT/'models/angles/angles_results.json';report=json.loads(path.read_text());art=ROOT/'models/angles/artifacts';art.mkdir(exist_ok=True)
 if (art/'holdout_started.json').exists():raise SystemExit('Angle holdout already opened. Retained results must be used.')
 selected={}
 for r in report['rows']:
  if r['bh_pass'] and r['angle'].endswith(':incremental') and r['effect']>0:selected.setdefault((r['league'],r['market']),[]).append(r)
 # Freeze every feature and coefficient before accessing any holdout labels.
 models={}
 for (lg,mk),rows in selected.items():
  here=ROOT/'models/v2'/lg;df=pd.read_pickle(here/'artifacts/v3/features.pkl');e=json.loads((here/'results.json').read_text())['markets'][mk];a=np.load(here/'artifacts/v3'/f'{mk}_cv.npz',allow_pickle=True);f=e['chosen'];z=df[df.market==mk].copy() if lg=='nfl' else df.copy();z['id']=z['game_id' if lg=='nfl' else 'gid'].astype(str)+':'+z['player_id' if lg=='nfl' else 'pid'].astype(str);z=z.set_index('id').loc[a[f+'_id']];p=np.clip(a[f+'_p'][:,0],1e-6,1-1e-6);y=a[f+'_truth'][:,0];names=[r['angle'].split(':')[0] for r in rows];X=np.column_stack([feature(z,n,lg,mk) for n in names]);mean=X.mean(0);scale=np.maximum(X.std(0),1e-6);X=(X-mean)/scale
  models[mk]=dict(league=lg,base=f,angles=names,mean=mean.tolist(),scale=scale.tolist(),coef=fit(p,y,X).tolist(),individual=[fit(p,y,X[:,[i]]).tolist() for i in range(len(names))])
 (art/'selection.json').write_text(json.dumps(models,indent=2));(art/'holdout_started.json').write_text(json.dumps({'frozen_selection':'selection.json','caveat':'2025 season previously examined in v2/v3; no fresh blind holdout claim'}))
 outcomes={}
 for mk,m in models.items():
  lg=m['league']
  if lg!='nfl':continue
  here=ROOT/'models/v2/nfl';sys.path.insert(0,str(here));import core
  df=pd.read_pickle(here/'artifacts/v3/features.pkl');z=df[df.market==mk];tr=z[z.season<2025];va=z[z.season==2025];cols=pickle.load(open(here/'artifacts'/f'{mk}.pkl','rb')).cols;base=core.Model(m['base'],mk,cols).fit(tr);p=np.clip(base.prob(va,va.line.values),1e-6,1-1e-6);y=(va.y.values>va.line.values).astype(float);X=(np.column_stack([feature(va,n,lg,mk) for n in m['angles']])-m['mean'])/m['scale'];o=np.log(p/(1-p));details=[]
  for i,n in enumerate(m['angles']):
   b=m['individual'][i];pp=1/(1+np.exp(-(o+b[0]+b[1]*X[:,i])));delta=bootstrap(loss(p,y)-loss(pp,y),va.date.values);details.append(dict(angle=n,delta=delta,confirmed=delta[1]>0))
   row=next(r for r in selected[(lg,mk)] if r['angle']==n+':incremental');row['holdout_confirmed']=bool(delta[1]>0);row['verdict']='kept' if delta[1]>0 else 'rejected';row['notes']+=' Frozen 2025 confirmation baseline-minus-angle loss: '+str(delta)+'. Season previously examined in v2/v3.'
  b=np.array(m['coef']);pp=1/(1+np.exp(-(o+b[0]+X@b[1:])));delta=bootstrap(loss(p,y)-loss(pp,y),va.date.values);outcomes[mk]=dict(individual=details,joint_delta=delta,holdout_logloss=float(loss(pp,y).mean()),baseline_logloss=float(loss(p,y).mean()),brier=float(np.mean((pp-y)**2)),ship=bool(delta[1]>0 and all(d['confirmed'] for d in details)))
 report['confirmation']=outcomes;report['holdout_policy']='Frozen one-look experiment on 2025; same season previously examined by v2/v3, so not fresh blind evidence.';path.write_text(json.dumps(report,indent=2,allow_nan=False));(art/'completed.json').write_text(json.dumps(outcomes,indent=2));print(json.dumps(outcomes,indent=2))
if __name__=='__main__':run()
