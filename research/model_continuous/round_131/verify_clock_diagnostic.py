#!/usr/bin/env python3
"""Independent vectorized arithmetic check on saved clock rows."""
import json
import numpy as np
import pandas as pd
from pathlib import Path
p=Path('research/model_continuous/round_131')
a=json.loads((p/'clock_diagnostic.json').read_text())
x=pd.read_csv('research/model_continuous/round_125/live_clock_rows.csv.gz',usecols=['gid','current','threshold','p_clock','p_ignore','y'])
reached=x.current>=x.threshold
assert reached.sum()==a['already_hit_rows_excluded']
assert (x.loc[reached,'p_clock']==1).all() and (x.loc[reached,'p_ignore']==1).all() and (x.loc[reached,'y']==1).all()
y=x.loc[~reached].copy(); assert len(y)==a['unresolved_rows'] and y.gid.nunique()==a['games'] and y.y.sum()==a['hits']
p1=y.p_clock.to_numpy(); p0=y.p_ignore.to_numpy(); actual=y.y.to_numpy()
b=(p1-actual)**2-(p0-actual)**2
p1=np.clip(p1,.001,.999); p0=np.clip(p0,.001,.999)
l=-actual*np.log(p1)-(1-actual)*np.log1p(-p1)+actual*np.log(p0)+(1-actual)*np.log1p(-p0)
assert abs(b.mean()-a['brier_clock_minus_ignore'])<1e-12 and abs(l.mean()-a['ll_clock_minus_ignore'])<1e-12
g=pd.DataFrame({'gid':y.gid,'b':b,'l':l}).groupby('gid')[['b','l']].sum()
for metric,key in [('b','brier'),('l','ll')]:
 assert int((g[metric]<0).sum())==a['games_favor_clock_'+key]
 assert int((g[metric]>0).sum())==a['games_favor_ignore_'+key]
 assert int((g[metric]==0).sum())==a['games_tied_'+key]
prior=json.loads(Path('research/model_continuous/round_125/live_clock_results.json').read_text())
print(json.dumps({'rows':len(x),'reached':int(reached.sum()),'unresolved':len(y),'games':len(g),'hits':int(y.y.sum()),'brier':float(b.mean()),'ll':float(l.mean()),'game_sign_counts_checked':True,'mean_times_unresolved_fraction_brier':float(b.mean()*len(y)/len(x)),'mean_times_unresolved_fraction_ll':float(l.mean()*len(y)/len(x)),'note':'Reached states have identical p and zero loss difference, so this slice mechanically rescales the pooled result; game signs are per-game sums and do not establish independent evidence.'},indent=2))
