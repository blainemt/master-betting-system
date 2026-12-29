#!/usr/bin/env python3
"""Round 130 fixed-pair survivor probability diagnostic. No venue or held-out data."""
import os
for v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[v]='1'
import hashlib, importlib.util, json, subprocess, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.exceptions import ConvergenceWarning

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
os.chdir(ROOT)
reg=str((HERE/'PREREG.md').relative_to(ROOT))
commit=subprocess.check_output(['git','log','-1','--format=%H','--',reg],text=True).strip()
assert subprocess.check_output(['git','show',f'{commit}:{reg}'])==(HERE/'PREREG.md').read_bytes()
spec=importlib.util.spec_from_file_location('r65',HERE.parent/'round_65/study.py')
r65=importlib.util.module_from_spec(spec); spec.loader.exec_module(r65); r65.YEARS=range(2022,2027)
r64=r65.r64
paths=[HERE.parent/'round_65/study.py',HERE.parent/'round_64/study.py',HERE.parent/'round_129/study.py']
hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
a=r65.scan(r64.PBP,['game_id','date','home','away','h_q1','h_q2','a_q1','a_q2'],True)
b=r65.scan(r64.GAMES,['gid','date','home','away','src','neutral','hs','as_'],False)
def counts(z): return {str(y):int((z.season_end==y).sum()) for y in range(2022,2027)}
funnel={'pbp_read':counts(a),'historical_read':counts(b)}
keys=['date','home_team','away_team']
for c in ('hs','as_','neutral'): b[c]=pd.to_numeric(b[c],errors='coerce')
b=b[b.date.notna() & b.home_team.notna() & b.away_team.notna() & b.home_team.ne(b.away_team) & b.gid.notna() & b.src.notna() & b.gid.astype(str).ne('') & b.src.astype(str).ne('') & b.neutral.eq(0) & np.isfinite(b.hs) & np.isfinite(b.as_) & b.hs.ge(0) & b.as_.ge(0) & b.hs.ne(b.as_)].copy()
conflict=b.groupby(keys)[['hs','as_']].transform('nunique').gt(1).any(axis=1)
funnel['historical_conflicts']=counts(b[conflict]);b=b[~conflict].sort_values(keys+['src','gid']).drop_duplicates(keys)
b=b[~b.duplicated(['src','gid'],keep=False)];funnel['historical_unique']=counts(b)
a['game_id']=pd.to_numeric(a.game_id,errors='coerce')
a=a[a.date.notna() & a.home_team.notna() & a.away_team.notna() & a.home_team.ne(a.away_team) & a.game_id.notna() & a.game_id.floordiv(10000000).eq(2)].copy()
a=a[~a.duplicated(keys,keep=False)&~a.duplicated('game_id',keep=False)];funnel['pbp_unique_regular']=counts(a)
d=a.merge(b,on=keys,how='inner',suffixes=('_pbp','_hist'),validate='one_to_one')
assert d.season_end_pbp.eq(d.season_end_hist).all()
d['season_end']=d.season_end_pbp;funnel['matched']=counts(d)
cols=['h_q1','h_q2','a_q1','a_q2']
for c in cols:d[c]=pd.to_numeric(d[c],errors='coerce')
good=np.isfinite(d[cols]).all(axis=1)&d[cols].ge(0).all(axis=1)&d[cols].le(80).all(axis=1)&d[cols].mod(1).eq(0).all(axis=1)
good &= (d.h_q1+d.h_q2).le(d.hs)&(d.a_q1+d.a_q2).le(d.as_)
d=d[good].copy();funnel['valid_quarters']=counts(d)
d=d[d.h_q1.gt(d.a_q1)].copy().sort_values(['season_end','date','game_id']);funnel['survivors']=counts(d)
assert not d.game_id.duplicated().any() and not d.duplicated(keys).any()
d['q1_margin']=(d.h_q1-d.a_q1)/20
d['q1_total']=(d.h_q1+d.a_q1)/100
d['margin']=(d.h_q1+d.h_q2-d.a_q1-d.a_q2)/20
d['path']=(d.h_q2-d.a_q2-d.h_q1+d.a_q1)/20
d['total']=(d.h_q1+d.h_q2+d.a_q1+d.a_q2)/100
d['accel']=(d.h_q2+d.a_q2-d.h_q1-d.a_q1)/20
d['interaction']=d['margin']*d['accel']
d['y']=(d.hs>d.as_).astype(int)
train=d[d.season_end.isin([2022,2023,2024])].copy()

# The matching/filter block above is byte-derived from R129; forecasts and pairing are fixed in R130.
out={'prereg_commit':commit,'code_hashes_sha256':hashes,'funnel':funnel,'train_n':len(train),'tests_planned':4,'diagnostic_tests_run':0,'economic_tests_run':0,'wider_adaptive_multiplicity':'unknown','seasons':{}}
if len(train)<100 or train.y.nunique()!=2:
 out['status']='insufficient discovery'; (HERE/'results.json').write_text(json.dumps(out,indent=2)+'\n'); raise SystemExit(0)
with warnings.catch_warnings():
 warnings.filterwarnings('error',category=ConvergenceWarning)
 model=LogisticRegression(C=1,solver='lbfgs',max_iter=2000).fit(train[['margin','total']],train.y)
out['model']={'intercept':float(model.intercept_[0]),'coef':model.coef_[0].tolist(),'iterations':int(model.n_iter_[0])}
pairs=[]
for date,g in d[d.season_end.isin([2025,2026])].groupby('date',sort=True):
 g=g.sort_values('game_id').copy()
 g['prob']=np.clip(model.predict_proba(g[['margin','total']])[:,1],1e-12,1-1e-12)
 records=list(g.itertuples())
 for i in range(0,len(records)-1,2):
  a,b=records[i:i+2]
  assert a.game_id!=b.game_id and a.season_end==b.season_end
  pairs.append({'date':date,'season':int(a.season_end),'g1':int(a.game_id),'g2':int(b.game_id),'p1':float(a.prob),'p2':float(b.prob),'y1':int(a.y),'y2':int(b.y)})
z=pd.DataFrame(pairs)
assert len(set(z.g1).intersection(set(z.g2)))==0 and not z.g1.duplicated().any() and not z.g2.duplicated().any()
def infer(v,labels,seed,do_p):
 _,idx=np.unique(np.asarray(labels),return_inverse=True); sums=np.bincount(idx,weights=v); sizes=np.bincount(idx); n=len(sums)
 rng=np.random.default_rng(seed); boot=np.empty(10000)
 for i in range(100):
  x=rng.integers(0,n,(100,n)); boot[i*100:(i+1)*100]=sums[x].sum(axis=1)/sizes[x].sum(axis=1)
 result={'ci_95':[float(t) for t in np.percentile(boot,[2.5,97.5])]}
 if do_p:
  rng=np.random.default_rng(seed+200); exceed=0; observed=abs(sums.sum())
  for i in range(200):
   signs=rng.integers(0,2,(100,n))*2-1; exceed+=int((np.abs(signs@sums)>=observed-1e-12).sum())
  result['p_two_sided']=float((1+exceed)/20001)
 return result
def summarize(q,seed,do_p=False):
 p=q.p1.to_numpy()*q.p2.to_numpy(); y=q.y1.to_numpy()*q.y2.to_numpy()
 residual=(q.y1.to_numpy()-q.p1.to_numpy())*(q.y2.to_numpy()-q.p2.to_numpy())
 joint=y-p
 metrics={'pairs':len(q),'dates':int(q.date.nunique()),'joint_wins':int(y.sum()),'mean_joint_prediction':float(p.mean()),'joint_observed':float(y.mean()),'joint_calibration':float(joint.mean()),'leg_predicted':float((q.p1.sum()+q.p2.sum())/(2*len(q))),'leg_observed':float((q.y1.sum()+q.y2.sum())/(2*len(q))),'residual_cross_product':float(residual.mean()),'joint_log_loss':float((-(y*np.log(p)+(1-y)*np.log1p(-p))).mean()),'joint_brier':float(((y-p)**2).mean())}
 metrics['joint_inference']=infer(joint,q.date,seed,do_p);metrics['residual_inference']=infer(residual,q.date,seed+1000,do_p)
 return metrics
valid=True
for yr in (2025,2026):
 q=z[z.season.eq(yr)]; counts={'pairs':len(q),'dates':int(q.date.nunique())}
 if counts['pairs']<30 or counts['dates']<20:
  valid=False;out['seasons'][str(yr)]={**counts,'status':'unestimable'}
 else:out['seasons'][str(yr)]=summarize(q,130000+yr)
if valid:
 out['pooled']=summarize(z,130999,True);out['diagnostic_tests_run']=2
 ps=[out['pooled']['joint_inference']['p_two_sided'],out['pooled']['residual_inference']['p_two_sided'],1.,1.]
 out['bh_q']=r65.adjust(ps);out['by_q']=r65.adjust(ps,True)
 gates=[]
 for i,(key,inf) in enumerate([('joint_calibration','joint_inference'),('residual_cross_product','residual_inference')]):
  x=out['seasons']['2025'][key];y=out['seasons']['2026'][key];ci=out['pooled'][inf]['ci_95']
  gates.append(bool(x*y>0 and ci[0]*ci[1]>0 and out['by_q'][i]<.05))
 out['diagnostic_gates']=gates
else:out['pooled']={'status':'unestimable due to seasonal gate'}
(HERE/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2,sort_keys=True))
