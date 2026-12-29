#!/usr/bin/env python3
import gzip,hashlib,json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit,logit
D=Path(__file__).resolve().parent
src=D.parent/'round_173/cohort.json'; raw=D.parent/'round_25/cohort.json.gz'
r=json.loads((D/'results.json').read_text()); saved=json.loads((D/'cohort.json').read_text())
assert hashlib.sha256(src.read_bytes()).hexdigest()==r['source_sha256']
x=pd.DataFrame(json.load(gzip.open(raw,'rt'))['legs'])
x=x[(x.date<'2026-11-29') & x.series.isin(['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBAPRA'])].copy()
t=x.ticker.str.split('-'); x=x[t.map(len).eq(4)].copy(); t=x.ticker.str.split('-')
x=x[(t.str[0]==x.series)&t.str[-1].str.fullmatch(r'\d+')&x.side.isin(['yes','no'])&x.y.isin([0,1])&x.p.between(0,1,inclusive='neither')&x.ask.between(0,1,inclusive='neither')].copy()
x['threshold']=x.ticker.str.split('-').str[-1].astype(int); x=x[x.threshold>0]; x=x[~x.duplicated(['date','ticker'],keep=False)].copy()
x['yp']=x.p.where(x.side.eq('yes'),1-x.p); x['yy']=x.y.where(x.side.eq('yes'),1-x.y)
g=['date','game','player']; comp=x[x.series.ne('KXNBAPRA')]; pra=x[x.series.eq('KXNBAPRA')]
pairs=comp.merge(comp,on=g+['series'],suffixes=('_lo','_hi')); pairs=pairs[pairs.threshold_lo<pairs.threshold_hi].merge(pra,left_on=g+['threshold_hi'],right_on=g+['threshold'])
def collect(z):
 keys={(dt,t) for col in ['ticker_lo','ticker_hi','ticker'] for dt,t in zip(z.date,z[col])}
 return x[[ (dt,t) in keys for dt,t in zip(x.date,x.ticker) ]]
tr=pairs[pairs.date<='2026-11-25']; te=pairs[pairs.date=='2026-11-27']; a=collect(tr); b=collect(te)

assert len(tr)==r['train']['pairs'] and len(a)==r['train']['legs']
assert len(te)==r['test']['pairs'] and len(b)==r['test']['legs']
assert len(set(zip(a.date,a.game)))==r['train']['games'] and len(set(zip(b.date,b.game)))==r['test']['games']
assert sorted(a.date.unique())==r['train']['dates'] and sorted(b.date.unique())==r['test']['dates']
assert len(set(zip(b.date,b.game,b.player)))==r['test']['player_games']
assert dict(te.series_x.value_counts())==r['test']['series']
gap=(tr.yp_lo-tr.yp_hi).clip(lower=0).to_numpy(); iy=(tr.yy_lo-tr.yy_hi).to_numpy()
assert set(iy)<=set([0,1]) and int(sum(iy))==r['train']['interval_hits']
# Independently minimize each smooth segment and compare global minimum.
breaks=sorted({0.,3.,*(1/v for v in gap if v>1/3)})
objective=lambda q: float(np.mean((np.minimum(1,q*gap)-iy)**2))
candidates=[(objective(v),v) for v in breaks]
for left,right in zip(breaks,breaks[1:]):
 fit=minimize_scalar(objective,bounds=(left,right),method='bounded',options={'xatol':1e-13})
 candidates.append((fit.fun,fit.x))
best=min(candidates); coef=r['train']['coefficient']
assert abs(objective(coef)-best[0])<1e-12 and abs(coef-best[1])<1e-6
assert abs(objective(coef)-r['train']['interval_brier'])<1e-12 and abs(objective(1)-r['train']['interval_brier_unscaled'])<1e-12
g=(te.yp_lo-te.yp_hi).clip(lower=0); z=te.yy_lo-te.yy_hi
q0=te.yp_lo*(1-te.yp); q1=np.minimum(q0,g); mass=np.minimum(1,coef*g); candidate=np.minimum(q0,mass); joint_y=te.yy_lo*(1-te.yy)
assert int((te.yp_lo<te.yp_hi).sum())==r['test']['ordering_failures']
assert int((~z.isin([0,1])).sum())==r['test']['interval_grade_failures']
assert int(((te.yy_hi==1)&(te.yy==0)).sum())==r['test']['pra_constraint_failures']
assert int((abs(candidate-q1)>1e-12).sum())==r['test']['changed_vs_original_cap']
def check(p,y,ref):
 p=np.asarray(p); y=np.asarray(y); c=np.clip(p,.001,.999)
 for v,e in [(len(y),ref['n']),(sum(y),ref['hits']),(np.mean(p),ref['mean_p']),(np.mean((p-y)**2),ref['brier']),(np.mean(-y*np.log(c)-(1-y)*np.log1p(-c)),ref['log_loss'])]: assert abs(v-e)<1e-12
for k,p in [('q0',q0),('q1',q1),('candidate',candidate)]: check(p,joint_y,r['test']['joint'][k])
for k,p in [('original',g),('fitted',mass)]: check(p,z,r['test']['interval'][k])
for k in ('p','ask'): check(b[k],b.y,r['test']['sides'][k])
assert len(saved['train_pairs'])==len(tr) and len(saved['test_pairs'])==len(te) and len(saved['test_legs'])==len(b)
print(json.dumps({'round25_independent_reconstruction':'pass','independent_piecewise_optimizer_coefficient':best[1],'cohort_counts_and_scores':'pass','logical_constraints':'pass'},indent=2))
