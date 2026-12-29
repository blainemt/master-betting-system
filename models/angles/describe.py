"""Descriptive CV hit-rate slices; no new tests or holdout access."""
import json
import numpy as np
import pandas as pd
from models.angles.harness import ROOT,feature
from models.angles.metadata import enrich

def run():
 path=ROOT/'models/angles/angles_results.json';report=json.loads(path.read_text());signals={}
 for lg in ['nba','nhl','nfl']:
  here=ROOT/'models/v2'/lg;df=enrich(pd.read_pickle(here/'artifacts/v3/features.pkl'),lg);results=json.loads((here/'results.json').read_text())
  for mk,e in results['markets'].items():
   f=e.get('pre_angles_chosen',e['chosen']);a=np.load(here/'artifacts/v3'/f'{mk}_cv.npz',allow_pickle=True)
   if f+'_p' not in a:continue
   z=df[df.market==mk].copy() if lg=='nfl' else df.copy();z['id']=z['game_id' if lg=='nfl' else 'gid'].astype(str)+':'+z['player_id' if lg=='nfl' else 'pid'].astype(str);z=z.set_index('id').loc[a[f+'_id']];p=a[f+'_p'][:,0];y=a[f+'_truth'][:,0]
   if mk=='targets6':
    mask=z.season.values==2024;z=z.iloc[np.flatnonzero(mask)];p=p[mask];y=y[mask]
   names={r['angle'].split(':')[0] for r in report['rows'] if r['league']==lg and r['market']==mk and r['angle'].endswith(':residual') and r['n']>0}
   for name in names:
    x=feature(z,name,lg,mk)
    if x is None:continue
    threshold=float(np.median(x));cuts={'above_cv_median':x>threshold,'at_or_below_cv_median':x<=threshold};groups={}
    for key,mask in cuts.items():
     if mask.any():groups[key]=dict(n=int(mask.sum()),over_hit_rate=float(y[mask].mean()),under_hit_rate=float(1-y[mask].mean()),mean_model_over=float(p[mask].mean()),over_rate_minus_model=float((y[mask]-p[mask]).mean()))
    signals[f'{lg}/{mk}/{name}']=dict(threshold=threshold,groups=groups)
 report['raw_hit_rate_slices']={'policy':'Descriptive CV median split, not a threshold tuned on outcomes; no additional p-values or holdout look. Formal residual test is standardized continuous-angle covariance.','signals':signals};path.write_text(json.dumps(report,indent=2,allow_nan=False));print('Wrote',len(signals),'descriptive hit-rate slices')
if __name__=='__main__':run()
