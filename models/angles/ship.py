"""Train only frozen, confirmed v4 composites; retain prior family metadata."""
import json,pickle,sys
import numpy as np
import pandas as pd
from models.angles.harness import ROOT,feature,probe,loss
from models.angles.v4 import AngleModel

def run():
 art=ROOT/'models/angles/artifacts';specs=json.loads((art/'selection.json').read_text());confirmed=json.loads((art/'completed.json').read_text());here=ROOT/'models/v2/nfl';sys.path.insert(0,str(here));import core
 report=json.loads((here/'results.json').read_text());df=pd.read_pickle(here/'artifacts/v3/features.pkl');dest=here/'artifacts/v4';dest.mkdir(exist_ok=True)
 for mk,spec in specs.items():
  if not confirmed[mk]['ship']:continue
  z=df[df.market==mk];cols=pickle.load(open(here/'artifacts'/f'{mk}.pkl','rb')).cols;train=z[z.date<'2026-10-20'];m=AngleModel(core.Model(spec['base'],mk,cols).fit(train),spec);m.train_max_date=train.date.max();pickle.dump(m,open(dest/f'{mk}.pkl','wb'))
  a=np.load(here/'artifacts/v3'/f'{mk}_cv.npz',allow_pickle=True);f=spec['base'];z=z.copy();z['id']=z.game_id.astype(str)+':'+z.player_id.astype(str);z=z.set_index('id').loc[a[f+'_id']];p=np.clip(a[f+'_p'][:,0],1e-6,1-1e-6);y=a[f+'_truth'][:,0];dates=a[f+'_date'].astype(str)
  # CV composite is evaluated chronologically using the frozen selected features.
  from models.angles.confirm import fit
  X=np.column_stack([feature(z,n,'nfl',mk) for n in spec['angles']]);out=p.copy()
  for season in sorted(z.season.unique()):
   va=z.season.values==season;tr=dates<min(dates[va])
   if tr.sum()<200:continue
   mean=X[tr].mean(0);scale=np.maximum(X[tr].std(0),1e-6);b=fit(p[tr],y[tr],(X[tr]-mean)/scale);o=np.log(p[va]/(1-p[va]))+b[0]+((X[va]-mean)/scale)@b[1:];out[va]=1/(1+np.exp(-o))
  ok=np.isfinite(out);cv=dict(n=int(ok.sum()),logloss=float(loss(out[ok],y[ok]).mean()),brier=float(((out[ok]-y[ok])**2).mean()));h=confirmed[mk];e=report['markets'][mk];e['pre_angles_chosen']=spec['base'];e['chosen']='v4_angle_tilt';e['families']['v4_angle_tilt']={'cv':cv,'holdout':dict(n=int((df[(df.market==mk)].season==2025).sum()),logloss=h['holdout_logloss'],brier=h['brier']),'holdout_ci_vs_previous':dict(zip(['diff','lo','hi','p_value'],h['joint_delta'])),'notes':'Frozen globally BH-selected feature-conditioned CDF log-odds tilt. First CV season uses unchanged base probabilities (no prior OOF calibration history); all original CV rows retained. Composite CV after feature selection is exploratory. Holdout season was examined previously in v2/v3. Full monotone yard quantiles exported; prior model refit through operational cutoff.'}
 (here/'results.json').write_text(json.dumps(report,indent=2,allow_nan=False));print('Trained confirmed v4 families')
if __name__=='__main__':run()
