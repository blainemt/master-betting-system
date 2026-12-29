#!/usr/bin/env python3
import gzip,hashlib,json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
D=Path(__file__).resolve().parent
r=json.loads((D/'results.json').read_text()); saved=json.loads((D/'cohort.json').read_text())
src=D.parent/'round_173/cohort.json'
assert hashlib.sha256(src.read_bytes()).hexdigest()==r['source_sha256']
x=pd.DataFrame(json.load(gzip.open(D.parent/'round_25/cohort.json.gz','rt'))['legs'])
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
for frame in (tr,te):
 z=frame.yy_lo-frame.yy_hi; y=frame.yy_lo*(1-frame.yy)
 assert z.isin([0,1]).all() and (frame.yp_lo>=frame.yp_hi).all() and (y<=z).all()
assert len(tr)==r['train']['triads']==len(saved['train_pairs']) and len(a)==r['train']['legs']
assert len(te)==r['test']['pairs']==len(saved['test_pairs']) and len(b)==r['test']['legs']==len(saved['test_legs'])
assert len(set(zip(a.date,a.game)))==r['train']['games'] and len(set(zip(b.date,b.game)))==r['test']['games']
assert sorted(a.date.unique())==r['train']['dates'] and sorted(b.date.unique())==r['test']['dates']
assert len(set(zip(b.date,b.game,b.player)))==r['test']['player_games'] and dict(te.series_x.value_counts())==r['test']['series']
z=tr.yy_lo-tr.yy_hi; y=tr.yy_lo*(1-tr.yy); c=y.sum()/z.sum() if z.sum() else 0
assert int(z.sum())==r['train']['interval_hits'] and int(y.sum())==r['train']['joint_hits'] and abs(c-r['train']['conditional_fraction'])<1e-12
# Verify the previously fitted interval multiplier independently over its piecewise regions.
gap=(tr.yp_lo-tr.yp_hi).clip(lower=0).to_numpy(); z=z.to_numpy()
breaks=sorted({0.,3.,*(1/v for v in gap if v>1/3)})
f=lambda v:np.mean((np.minimum(1,v*gap)-z)**2)
opts=[(f(v),v) for v in breaks]
for lo,hi in zip(breaks,breaks[1:]):
 opt=minimize_scalar(f,bounds=(lo,hi),method='bounded',options={'xatol':1e-13}); opts.append((opt.fun,opt.x))
old=r['train']['interval_mass_coefficient']; assert abs(f(old)-min(opts)[0])<1e-12
G=(te.yp_lo-te.yp_hi).clip(lower=0); Q=te.yp_lo*(1-te.yp); cap=np.minimum(Q,G); conditional=np.minimum(Q,G*c); target=te.yy_lo*(1-te.yy)
assert int((te.yy_lo-te.yy_hi).sum())==r['test']['interval_hits']
assert int((abs(conditional-cap)>1e-12).sum())==r['test']['changed_vs_cap']
def check(p,y,ref):
 p=np.asarray(p); y=np.asarray(y); clipped=np.clip(p,.001,.999)
 for v,e in [(len(y),ref['n']),(sum(y),ref['hits']),(np.mean(p),ref['mean_p']),(np.mean((p-y)**2),ref['brier']),(np.mean(-y*np.log(clipped)-(1-y)*np.log1p(-clipped)),ref['log_loss'])]: assert abs(v-e)<1e-12
for k,p in [('q0',Q),('q1',cap),('q_interval',np.minimum(Q,np.minimum(1,old*G))),('q_cond',conditional)]:check(p,target,r['test']['joint'][k])
for k in ('p','ask'):check(b[k],b.y,r['test']['sides'][k])
# Post-hoc context: reproduce the earlier uniform-shrink joint on these exact rows.
prior=json.loads((D.parent/'round_175/results.json').read_text())
assert prior['source_sha256']==r['source_sha256']
w=max(0,min(1,1-4*np.mean((a.p-a.y)**2)))
assert abs(w-prior['train']['uniform_weight'])<1e-12
u=lambda p:.5+w*(p-.5)
q_uniform=np.minimum(u(te.yp_lo)*(1-u(te.yp)),(u(te.yp_lo)-u(te.yp_hi)).clip(lower=0))
check(q_uniform,target,prior['test']['joint']['q2'])
result={'source_hash':'pass','independent_round25_reconstruction':'pass','counts_and_logical_constraints':'pass','training_fraction_and_prior_interval_fit':'pass','all_joint_and_individual_scores':'pass','post_hoc_prior_uniform_score':'pass'}
(D/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
