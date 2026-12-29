#!/usr/bin/env python3
import gzip,hashlib,json,math
from pathlib import Path
import numpy as np
import pandas as pd
D=Path(__file__).resolve().parent
raw=D.parent/'round_25/cohort.json.gz'; src=D.parent/'round_173/cohort.json'
r=json.loads((D/'results.json').read_text()); saved=json.loads((D/'cohort.json').read_text())
assert hashlib.sha256(src.read_bytes()).hexdigest()==r['source_sha256']
x=pd.DataFrame(json.load(gzip.open(raw,'rt'))['legs'])
x=x[(x.date<'2026-11-29') & x.series.isin(['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBAPRA'])].copy()
split=x.ticker.str.split('-'); x=x[split.map(len).eq(4)].copy(); split=x.ticker.str.split('-')
x=x[(split.str[0]==x.series)&split.str[-1].str.fullmatch(r'\d+')&x.side.isin(['yes','no'])&x.y.isin([0,1])&x.p.between(0,1,inclusive='neither')&x.ask.between(0,1,inclusive='neither')].copy()
x['threshold']=x.ticker.str.split('-').str[-1].astype(int); x=x[x.threshold>0]; x=x[~x.duplicated(['date','ticker'],keep=False)].copy()
x['yp']=x.p.where(x.side.eq('yes'),1-x.p); x['yy']=x.y.where(x.side.eq('yes'),1-x.y)
g=['date','game','player']; c=x[x.series.ne('KXNBAPRA')]; pra=x[x.series.eq('KXNBAPRA')]
pairs=c.merge(c,on=g+['series'],suffixes=('_lo','_hi')); pairs=pairs[pairs.threshold_lo<pairs.threshold_hi].merge(pra,left_on=g+['threshold_hi'],right_on=g+['threshold'])
def collect(z):
 keys={(dt,t) for col in ['ticker_lo','ticker_hi','ticker'] for dt,t in zip(z.date,z[col])}
 return x[[ (dt,t) in keys for dt,t in zip(x.date,x.ticker) ]]
tr=pairs[pairs.date<='2026-11-25']; te=pairs[pairs.date=='2026-11-27']; a=collect(tr); b=collect(te)
w=np.clip(1-4*np.mean((a.p-a.y)**2),0,1)
assert abs(w-r['training']['weight'])<1e-12
assert len(tr)==r['training']['pairs'] and len(a)==r['training']['legs']==len(saved['training_legs'])
assert len(te)==r['test']['pairs']==len(saved['test_pairs']) and len(b)==r['test']['legs']==len(saved['test_legs'])
assert len(set(zip(b.date,b.game)))==r['test']['games'] and len(set(zip(b.date,b.game,b.player)))==r['test']['player_games']
assert dict(te.series_x.value_counts())==r['test']['series']
q0=te.yp_lo*(1-te.yp); q1=np.minimum(q0,np.maximum(0,te.yp_lo-te.yp_hi)); lo=.5+w*(te.yp_lo-.5); hi=.5+w*(te.yp_hi-.5); pp=.5+w*(te.yp-.5); q2=np.minimum(lo*(1-pp),np.maximum(0,lo-hi)); y=te.yy_lo*(1-te.yy)
assert int(((te.yp_lo-te.yp_hi)<0).sum())==r['test']['negative_bounds']
assert int((abs(q2-q1)>1e-12).sum())==r['test']['changed']
assert int(((te.yy_hi==1)&(te.yy==0)).sum())==0
def check(p,y,ref):
 p=np.asarray(p); y=np.asarray(y); clip=np.clip(p,.001,.999)
 for val,exp in [(np.mean(p),ref['mean_p']),(sum(y),ref['hits']),(np.mean((p-y)**2),ref['brier']),(np.mean(-y*np.log(clip)-(1-y)*np.log1p(-clip)),ref['log_loss'])]: assert abs(val-exp)<1e-12
for k,p in [('q0',q0),('q1',q1),('q2',q2)]:check(p,y,r['test']['joint'][k])
for k,p in [('model',b.p),('weighted',.5+w*(b.p-.5)),('ask',b.ask)]:check(p,b.y,r['test']['sides'][k])
out={'source_rebuilt_from_round25':'pass','source_hash':'pass','split_and_dedup':'pass','pair_and_leg_counts':'pass','weight_and_scores':'pass','binary_joint_constraint_violations':0}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
