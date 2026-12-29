#!/usr/bin/env python3
import gzip,hashlib,json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import brentq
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
lp=logit(np.clip(a.p,.001,.999)); root=brentq(lambda slope:np.mean((expit(slope*lp)-a.y)*lp),.1,10,xtol=1e-14)
slope=r['train']['slope']; assert abs(root-slope)<1e-6
w=np.clip(1-4*np.mean((a.p-a.y)**2),0,1); assert abs(w-r['train']['uniform_weight'])<1e-12
assert len(tr)==r['train']['pairs'] and len(a)==r['train']['legs']==len(saved['training_legs']) and len(set(zip(a.date,a.game)))==r['train']['games']
assert sorted(a.date.unique())==r['train']['dates'] and sorted(b.date.unique())==r['test']['dates']
assert len(te)==r['test']['pairs']==len(saved['test_pairs']) and len(b)==r['test']['legs']==len(saved['test_legs'])
assert len(set(zip(b.date,b.game)))==r['test']['games'] and len(set(zip(b.date,b.game,b.player)))==r['test']['player_games'] and dict(te.series_x.value_counts())==r['test']['series']
q0=te.yp_lo*(1-te.yp); q1=np.minimum(q0,np.maximum(0,te.yp_lo-te.yp_hi))
def U(p): return .5+w*(p-.5)
def E(p): return expit(slope*logit(np.clip(p,.001,.999)))
def cap(f): return np.minimum(f(te.yp_lo)*(1-f(te.yp)),np.maximum(0,f(te.yp_lo)-f(te.yp_hi)))
q2,q3=cap(U),cap(E); y=te.yy_lo*(1-te.yy)
assert int((te.yp_lo<te.yp_hi).sum())==r['test']['ordering_failures']
assert int((abs(q3-q1)>1e-12).sum())==r['test']['changed_vs_q1'] and int((abs(q3-q2)>1e-12).sum())==r['test']['changed_vs_q2']
assert ((te.yy_hi==1)&(te.yy==0)).sum()==0
def check(p,y,ref):
 p=np.asarray(p); y=np.asarray(y); c=np.clip(p,.001,.999)
 assert len(y)==ref['n']
 for v,e in [(np.mean(p),ref['mean_p']),(sum(y),ref['hits']),(np.mean((p-y)**2),ref['brier']),(np.mean(-y*np.log(c)-(1-y)*np.log1p(-c)),ref['log_loss'])]: assert abs(v-e)<1e-12
for k,p in [('q1',q1),('q2',q2),('q3',q3)]:check(p,y,r['test']['joint'][k])
for k,p in [('model',b.p),('uniform',U(b.p)),('endpoint',E(b.p)),('ask',b.ask)]:check(p,b.y,r['test']['sides'][k])
print(json.dumps({'round25_independent_reconstruction':'pass','slope_derivative_root':root,'cohort_counts_and_scores':'pass','ordering_and_joint_constraint':'pass'},indent=2))
