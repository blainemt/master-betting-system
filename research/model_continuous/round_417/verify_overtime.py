#!/usr/bin/env python3
"""Independently rejoin saved historical sides and recalculate paired scores."""
import collections,datetime,hashlib,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import ndtr
R=Path(__file__).resolve().parents[3]; O=Path(__file__).resolve().parent
rs=json.loads((O/'overtime_rows.json').read_text()); result=json.loads((O/'overtime_results.json').read_text())
assert len(rs)==len({r['game_id'] for r in rs})==result['n']
g=pd.read_parquet(R/'data/cbb/games.parquet');g=g[g.season==2027].copy();g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');g=g.sort_values(['start_utc','game_id']);prior=collections.defaultdict(list);features={}
for r in g.itertuples(index=False):
 ok=bool(r.final and pd.notna(r.home_h1) and pd.notna(r.away_h1) and pd.notna(r.periods) and pd.notna(r.regulation_periods) and r.regulation_periods==2 and r.periods>=r.regulation_periods)
 a=prior[int(r.home_id)][-3:];b=prior[int(r.away_id)][-3:]
 if ok and len(a)==len(b)==3 and all(v[0]<r.date and v[1] is not None for v in a+b):
  ah=sum(v[1] for v in a)/3;bh=sum(v[1] for v in b)/3;ao=sum(v[2] for v in a);bo=sum(v[2] for v in b)
  features[int(r.game_id)]={'date':r.date,'feature':(ao*bh+bo*ah)/100,'baseline':(ah+bh)/2,'target':r.home_h1+r.away_h1,'start':r.start_utc}
 item=(r.date,r.home_h1+r.away_h1 if ok else None,int(r.periods>r.regulation_periods) if ok else None)
 prior[int(r.home_id)].append(item);prior[int(r.away_id)].append(item)
train=[v for v in features.values() if '2026-11-01'<=v['date']<='2026-11-17'];assert len(train)==result['train_n']
for k in ('intercept','factor','combined'):
 X=np.array([[1]+([v['feature']] if k!='intercept' else [])+([v['baseline']] if k=='combined' else []) for v in train]);y=np.array([v['target'] for v in train]);coef=np.linalg.lstsq(X,y,rcond=None)[0];sd=np.sqrt(np.mean((X@coef-y)**2))
 assert np.allclose(coef,result['models'][k]['coef']) and math.isclose(sd,result['models'][k]['sd'])
a=pd.read_parquet(R/'research/strategy_lab/exp54_ncaab_1h_tt_last.parquet');a=a.set_index('ticker',verify_integrity=False)
for r in rs:
 f=features[r['game_id']];src=a.loc[r['ticker']];assert isinstance(src,pd.Series)
 assert str(src.game_id)==str(r['game_id']) and src.series=='KXNCAAMB1HTOTAL' and src.result==r['result'] and src.event_ticker==r['event_ticker']
 assert pd.Timestamp(src.start_utc)==f['start']==pd.Timestamp(r['start']) and pd.Timestamp(src.last_candle_end,unit='s',tz='UTC')==pd.Timestamp(r['candle_end'])<f['start']
 assert math.isclose(float(src.yes_ask),r['ask']) and math.isclose(float(src.yes_bid),r['bid']) and math.isclose(float(src.floor_strike),r['strike']) and src.yes_sub_title==f"Over {r['strike']:g} points"
 assert math.isclose(f['feature'],r['feature']) and math.isclose(f['baseline'],r['baseline']) and f['target']==r['home_h1']+r['away_h1'] and r['y']==int(f['target']>r['strike'])
 for k,m in result['models'].items():
  v=[1]+([r['feature']] if k!='intercept' else [])+([r['baseline']] if k=='combined' else [])
  assert math.isclose(float(ndtr((np.dot(v,m['coef'])-r['strike'])/m['sd'])),r[k],rel_tol=1e-12,abs_tol=1e-12)
for first,second,key in [('factor','intercept','factor_minus_intercept'),('combined','ask','combined_minus_ask')]:
 for metric in ('brier','log_loss'):
  def loss(p,y):
   if metric=='brier':return (p-y)**2
   p=min(.999,max(.001,p));return -(y*math.log(p)+(1-y)*math.log1p(-p))
  dif=np.array([loss(r[first],r['y'])-loss(r[second],r['y']) for r in rs]);rng=np.random.default_rng(417); idx=rng.integers(0,len(rs),size=(2000,len(rs))); ci=np.quantile(dif[idx].mean(axis=1),[.025,.975]);saved=result[key][metric]
  assert math.isclose(dif.mean(),saved['delta'],abs_tol=1e-12) and np.allclose(ci,saved['ci95'],atol=1e-12)
print(json.dumps({'checked_rows':len(rs),'checked_training_games':len(train),'unique_games':len({r['game_id'] for r in rs}),'dates':len({r['date'] for r in rs}),'hits':sum(r['y'] for r in rs),'nonzero_features':sum(r['feature']!=0 for r in rs),'source_timestamp_units':'unix seconds','status':'passed: feature, regression, market row, timestamps and scores; full rules and historical feed custody not established'},indent=2))
