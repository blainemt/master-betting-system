#!/usr/bin/env python3
"""Frozen prior-overtime by opponent first-half environment diagnostic."""
import collections,hashlib,json,re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import ndtr
ROOT=Path(__file__).resolve().parents[3]; OUT=Path(__file__).resolve().parent
files={'games':ROOT/'data/cbb/games.parquet','archive':ROOT/'research/strategy_lab/exp54_ncaab_1h_tt_last.parquet'}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();counts=collections.Counter()
g=pd.read_parquet(files['games']);g=g[g.season.eq(2027)].copy();g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');g=g.sort_values(['start_utc','game_id'])
prior=collections.defaultdict(list); rows=[]
for r in g.itertuples(index=False):
 prev=[prior[int(r.home_id)][-3:],prior[int(r.away_id)][-3:]]
 ok=bool(r.final and pd.notna(r.home_h1) and pd.notna(r.away_h1) and pd.notna(r.periods) and pd.notna(r.regulation_periods) and r.regulation_periods==2 and r.periods>=r.regulation_periods)
 if '2026-11-01'<=r.date<='2026-11-24' and ok:
  if any(len(x)!=3 for x in prev):counts['missing_three_prior']+=1
  elif any(v['date']>=r.date or v['half'] is None for x in prev for v in x):counts['invalid_prior_history']+=1
  else:
   ht=[np.mean([v['half'] for v in x]) for x in prev]; ot=[sum(v['ot'] for v in x) for x in prev]
   rows.append(dict(game_id=int(r.game_id),date=r.date,feature=float((ot[0]*ht[1]+ot[1]*ht[0])/100),baseline=float((ht[0]+ht[1])/2),half_total=float(r.home_h1+r.away_h1),home_h1=float(r.home_h1),away_h1=float(r.away_h1)))
 for t in (int(r.home_id),int(r.away_id)):
  prior[t].append({'date':r.date,'half':float(r.home_h1+r.away_h1) if ok else None,'ot':int(r.periods>r.regulation_periods) if ok else None})
d=pd.DataFrame(rows);train=d[d.date.le('2026-11-17')].copy();test=d[(d.date>='2026-11-18')&(d.date<='2026-11-24')].copy()
mat=lambda x,k:np.column_stack([np.ones(len(x))]+([x.feature.to_numpy()] if k!='intercept' else [])+([x.baseline.to_numpy()] if k=='combined' else []))
models={}
for k in ('intercept','factor','combined'):
 X=mat(train,k);beta,_,rank,_=np.linalg.lstsq(X,train.half_total.to_numpy(),rcond=None)
 if rank<X.shape[1]:raise RuntimeError('rank deficient '+k)
 sd=float(np.sqrt(np.mean((train.half_total.to_numpy()-X@beta)**2)))
 if sd<=0:raise RuntimeError('invalid residual scale')
 models[k]={'coef':beta.tolist(),'sd':sd}
a=pd.read_parquet(files['archive']);a=a[a.series.eq('KXNCAAMB1HTOTAL')].copy();a['start_dt']=pd.to_datetime(a.start_utc,utc=True,errors='coerce');a['end_dt']=pd.to_datetime(a.last_candle_end,unit='s',utc=True,errors='coerce');a['pt_date']=a.start_dt.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');a=a[(a.pt_date>='2026-11-18')&(a.pt_date<='2026-11-24')].copy();counts['archive_target_rows']=len(a)
a=a[~a.ticker.duplicated(keep=False)].copy();counts['unique_ticker_rows']=len(a)
num=pd.to_numeric(a.yes_sub_title.str.extract(r'^Over\s+([0-9]+(?:\.[0-9]+)?)\s+points$',flags=re.I,expand=False),errors='coerce');strike=pd.to_numeric(a.floor_strike,errors='coerce');bid=pd.to_numeric(a.yes_bid,errors='coerce');ask=pd.to_numeric(a.yes_ask,errors='coerce')
mask=(a.game_id.notna()&a.event_ticker.notna()&a.start_dt.notna()&a.end_dt.notna()&(a.end_dt<a.start_dt)&num.notna()&np.isfinite(strike)&((num-strike).abs()<1e-9)&((strike%1-.5).abs()<1e-9)&np.isfinite(bid)&np.isfinite(ask)&(bid>0)&(bid<=ask)&(ask<1))
a=a[mask].copy(); counts['valid_pregame_quote_rows']=len(a)
events=a.groupby('game_id').event_ticker.nunique();bad=set(events[events>1].index);counts['games_multiple_events']=len(bad);a=a[~a.game_id.isin(bad)].copy()
dup=a.duplicated(['event_ticker','floor_strike'],keep=False);counts['duplicate_strike_rows']=int(dup.sum());a=a[~dup].copy()
a['distance']=(a.yes_ask-.5).abs();a=a.sort_values(['game_id','distance','floor_strike','ticker'],kind='mergesort').drop_duplicates('game_id');counts['selected_preoutcome_games']=len(a)
a['game_id']=pd.to_numeric(a.game_id,errors='raise').astype('int64');a=a.merge(test,on='game_id',how='inner',validate='one_to_one');counts['selected_games_with_features']=len(a)
out=[]
for r in a.itertuples(index=False):
 if r.date!=r.pt_date:counts['date_mismatch']+=1;continue
 if r.result not in ('yes','no'):counts['nonbinary_market_result']+=1;continue
 if r.half_total==r.floor_strike or int(r.result=='yes')!=int(r.half_total>r.floor_strike):counts['result_score_mismatch']+=1;continue
 x={'game_id':int(r.game_id),'date':r.date,'ticker':r.ticker,'event_ticker':r.event_ticker,'start':r.start_dt.isoformat(),'candle_end':r.end_dt.isoformat(),'strike':float(r.floor_strike),'ask':float(r.yes_ask),'bid':float(r.yes_bid),'feature':float(r.feature),'baseline':float(r.baseline),'home_h1':r.home_h1,'away_h1':r.away_h1,'y':int(r.result=='yes'),'result':r.result}
 for k,m in models.items():
  X=[1]+([x['feature']] if k!='intercept' else [])+([x['baseline']] if k=='combined' else [])
  x[k]=float(ndtr((np.dot(X,m['coef'])-x['strike'])/m['sd']))
 out.append(x)
def compare(xs,a,b):
 if not xs:return None
 y=np.array([r['y'] for r in xs]);pa=np.array([r[a] for r in xs]);pb=np.array([r[b] for r in xs]);ans={}
 for metric in ('brier','log_loss'):
  if metric=='brier':diff=(pa-y)**2-(pb-y)**2
  else:
   aa=np.clip(pa,.001,.999);bb=np.clip(pb,.001,.999);diff=-(y*np.log(aa)+(1-y)*np.log1p(-aa))+(y*np.log(bb)+(1-y)*np.log1p(-bb))
  rng=np.random.default_rng(417);idx=rng.integers(0,len(xs),size=(2000,len(xs)));boot=diff[idx].mean(axis=1)
  ans[metric]={'delta':float(diff.mean()),'ci95':np.quantile(boot,[.025,.975]).tolist()}
 return ans
res={'hashes':{k:sha(v) for k,v in files.items()},'train_n':len(train),'train_dates':int(train.date.nunique()),'train_nonzero':int(train.feature.ne(0).sum()),'test_feature_n':len(test),'test_nonzero':int(test.feature.ne(0).sum()),'n':len(out),'dates':len({x['date'] for x in out}),'hits':sum(x['y'] for x in out),'scored_nonzero':sum(x['feature']!=0 for x in out),'mean_p':float(np.mean([x['combined'] for x in out])) if out else None,'mean_ask':float(np.mean([x['ask'] for x in out])) if out else None,'models':models,'exclusions':dict(counts),'factor_minus_intercept':compare(out,'factor','intercept'),'combined_minus_ask':compare(out,'combined','ask'),'book_close_same_strike_n':0,'book_close_reason':'closing_lines.parquet has full-game totals; no matching first-half close established'}
(OUT/'overtime_rows.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');(OUT/'overtime_results.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n');print(json.dumps(res,indent=2))
