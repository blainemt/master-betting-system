#!/usr/bin/env python3
import gzip,json,hashlib, math
from pathlib import Path
import pandas as pd
D=Path(__file__).resolve().parent; S=D.parent/'round_25/cohort.json.gz'
r=json.loads((D/'results.json').read_text()); saved=json.loads((D/'cohort.json').read_text())
x=pd.DataFrame(json.load(gzip.open(S,'rt'))['legs'])
x=x[(x.date<'2026-11-29') & x.series.isin(['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBAPRA'])].copy()
split=x.ticker.str.split('-'); x=x[split.map(len).eq(4)].copy(); split=x.ticker.str.split('-')
x=x[(split.str[0]==x.series) & split.str[-1].str.fullmatch(r'\d+') & x.side.isin(['yes','no']) & x.y.isin([0,1]) & x.p.between(0,1,inclusive='neither') & x.ask.between(0,1,inclusive='neither')].copy()
x['threshold']=x.ticker.str.split('-').str[-1].astype(int); x=x[x.threshold>0]; x=x[~x.duplicated(['date','ticker'],keep=False)].copy()
x['yp']=x.p.where(x.side.eq('yes'),1-x.p); x['yy']=x.y.where(x.side.eq('yes'),1-x.y)
g=['date','game','player']; components=x[x.series.ne('KXNBAPRA')]; pra=x[x.series.eq('KXNBAPRA')]
a=components.merge(components,on=g+['series'],suffixes=('_lo','_hi'))
a=a[a.threshold_lo<a.threshold_hi].merge(pra,left_on=g+['threshold_hi'],right_on=g+['threshold'])
a['pred0']=a.yp_lo*(1-a.yp); a['bound']=(a.yp_lo-a.yp_hi).clip(lower=0); a['pred1']=a[['pred0','bound']].min(axis=1); a['joint']=a.yy_lo*(1-a.yy)
assert len(a)==r['n_pairs'] and (a.pred1<a.pred0-1e-12).sum()==r['changed_pairs']
assert a.joint.sum()==r['independence']['hits'] and hashlib.sha256(S.read_bytes()).hexdigest()==r['source_sha256']
keys=set()
for col in ['ticker_lo','ticker_hi','ticker']:
 for dt,t in zip(a.date,a[col]):keys.add((dt,t))
y=x[[ (d,t) in keys for d,t in zip(x.date,x.ticker) ]]
assert len(y)==r['n_legs']==len(saved['legs']) and y.y.sum()==r['model']['hits']
assert len(set(zip(y.date,y.game)))==r['n_games'] and len(set(zip(y.date,y.game,y.player)))==r['n_player_games']
def verify(p, actual, ref):
 clipped=p.clip(.001,.999)
 b=((p-actual)**2).mean(); ll=(-(actual*clipped.map(math.log)+(1-actual)*(1-clipped).map(math.log))).mean()
 assert abs(b-ref['brier'])<1e-12 and abs(ll-ref['log_loss'])<1e-12
for p,actual,ref in [(y.p,y.y,r['model']),(y.ask,y.y,r['ask']),(a.pred0,a.joint,r['independence']),(a.pred1,a.joint,r['capped'])]:verify(p,actual,ref)
print(json.dumps({'independent_reconstruction':'pass','pairs':len(a),'legs':len(y),'games':r['n_games'],'dates':len(r['dates']),'player_games':r['n_player_games'],'score_arithmetic':'pass'},indent=2))
