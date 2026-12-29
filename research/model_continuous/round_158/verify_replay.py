#!/usr/bin/env python3
"""Check source replay, independently recalculate probabilities, losses and paired uncertainty."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import poisson
R=Path('research/model_continuous/round_158')
dtype={'gid':str,'pid':str}
a=pd.read_csv(R/'original_rows.csv.gz',dtype=dtype)
b=pd.read_csv(R/'corrected_rows.csv.gz',dtype=dtype)
old=pd.read_csv('research/model_continuous/round_125/live_clock_rows.csv.gz',dtype=dtype)
old=old[old.gid.isin(a.gid.unique())]
keys=['gid','pid','market','bucket']
assert not a.duplicated(keys).any() and not b.duplicated(keys).any()
joined=a.merge(old,on=keys,validate='one_to_one',suffixes=('_a','_old'),how='outer',indicator=True)
assert joined._merge.eq('both').all()
for f in ('clock','date'):
 assert joined[f+'_a'].astype(str).eq(joined[f+'_old'].astype(str)).all(),f
for f in ('remaining','current','threshold','prior_games','pregame_mean','p_ignore','p_clock','y'):
 assert np.allclose(joined[f+'_a'],joined[f+'_old'],atol=1e-11,rtol=1e-11),f
for df in (a,b):
 cur=df.current.to_numpy(); k=df.threshold.to_numpy(); mean=df.pregame_mean.to_numpy(); t=df.remaining.to_numpy()
 pi=np.where(cur>=k,1.,np.minimum(1.,poisson.sf(k-1,mean)/poisson.sf(cur-1,mean)))
 pc=np.where(cur>=k,1.,poisson.sf(k-cur-1,mean*t/48))
 assert np.allclose(df.p_ignore,pi,atol=1e-11,rtol=1e-11)
 assert np.allclose(df.p_clock,pc,atol=1e-11,rtol=1e-11)
 y=df.y.to_numpy(); pp=df.p_ignore.to_numpy(); pc=df.p_clock.to_numpy()
 df['bd']=(pc-y)**2-(pp-y)**2
 pc=np.clip(pc,.001,.999); pp=np.clip(pp,.001,.999)
 df['ld']=(-y*np.log(pc)-(1-y)*np.log(1-pc))-(-y*np.log(pp)-(1-y)*np.log(1-pp))
matched=a.merge(b,on=keys,validate='one_to_one',suffixes=('_old','_new'),how='outer',indicator=True)
counts=matched._merge.value_counts().to_dict()
assert counts.get('left_only',0)==0
paired=matched[matched._merge=='both'].copy()
for col in ('y','pregame_mean','remaining','threshold','prior_games'):
 assert np.allclose(paired[col+'_old'],paired[col+'_new'],atol=1e-11,rtol=1e-11)
rec=pd.read_csv('research/model_continuous/round_157/structured_rows.csv.gz',dtype=dtype)
assert len(rec)==4177
changes=rec.groupby(['before_excluded','after_excluded']).size().to_dict()
assert int(changes.get((1,0),0))==289 and int(changes.get((0,1),0))==0
assert counts.get('right_only',0)==4*int(changes[1,0])
assert len(a)==len(paired)

def res(df):
 return {'n':len(df),'games':int(df.gid.nunique()),'brier_clock_minus_ignore':float(df.bd.mean()),'ll_clock_minus_ignore':float(df.ld.mean())}
paired['bd_change']=paired.bd_new-paired.bd_old
paired['ld_change']=paired.ld_new-paired.ld_old
paired['same_cur']=paired.current_old.eq(paired.current_new)
# Bootstrap games once per metric, with the same resampled game multiplicities for all pairs.
rng=np.random.default_rng(158)
def ci(frame,cols):
 c=frame.groupby('gid')[cols].sum().sort_index(); ns=frame.groupby('gid').size().reindex(c.index).to_numpy(); sums=c.to_numpy(); out=[]
 for _ in range(2000):
  ix=rng.integers(0,len(ns),len(ns)); out.append(sums[ix].sum(axis=0)/ns[ix].sum())
 q=np.quantile(out,[.025,.975],axis=0)
 return {name:[float(q[0,i]),float(q[1,i])] for i,name in enumerate(cols)}
pairci=ci(paired,['bd_old','ld_old','bd_new','ld_new','bd_change','ld_change'])
allci=ci(b,['bd','ld'])
summary={'baseline_equals_round_125_rows':len(joined),'matched_unique_shots':json.loads((R/'original_results.json').read_text())['matched_shots_used'],'snapshot_join':counts,'paired_changed_current':int((~paired.same_cur).sum()),'paired_original':res(a),'paired_corrected':{'n':len(paired),'games':int(paired.gid.nunique()),'brier_clock_minus_ignore':float(paired.bd_new.mean()),'ll_clock_minus_ignore':float(paired.ld_new.mean())},'paired_correction_effect':{'brier':float(paired.bd_change.mean()),'log_loss':float(paired.ld_change.mean())},'paired_game_bootstrap_95_ci':pairci,'corrected_all_reconciled':res(b),'corrected_all_game_bootstrap_95_ci':allci,'records_reconciliation_transitions':{str(k):int(v) for k,v in changes.items()},'n_ask':0,'verification':'Original rows equal round 125 sampled rows; independently recomputed survival probabilities and losses; match old/new keys and reconcile inclusion transitions with round 157.'}
(R/'replay_verification.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
