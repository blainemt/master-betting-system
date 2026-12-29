#!/usr/bin/env python3
"""Exposed-development-only winner replay, fixed in PREREG.md."""
import json,re,sys
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import logit,expit
from scipy.stats import t as student_t
from sklearn.linear_model import LogisticRegression
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'research/cbb'))
from model import gt_probability
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
def key(s):return re.sub('[^a-z0-9]','',str(s).lower().replace('saint ','st ').replace('state','st'))
def loss(p,y):
 p=np.clip(np.asarray(p,float),.001,.999);y=np.asarray(y,float)
 return (p-y)**2,-(y*np.log(p)+(1-y)*np.log1p(-p))
def bootstrap(diff,ids,nboot=2000):
 codes,unique=pd.factorize(ids);n=len(unique)
 sums=np.bincount(codes,weights=diff,minlength=n);counts=np.bincount(codes,minlength=n)
 rng=np.random.default_rng(110428);indices=rng.integers(0,n,(nboot,n));arr=sums[indices].sum(axis=1)/counts[indices].sum(axis=1)
 return {'estimate':float(np.mean(diff)),'lo95':float(np.quantile(arr,.025)),'hi95':float(np.quantile(arr,.975)),'lo90':float(np.quantile(arr,.05)),'hi90':float(np.quantile(arr,.95))}
def calibration(p,y):
 bins=np.minimum((np.asarray(p)*10).astype(int),9);result=[];ece=0
 for i in range(10):
  m=bins==i;n=int(m.sum());pred=float(np.asarray(p)[m].mean()) if n else None;obs=float(np.asarray(y)[m].mean()) if n else None
  if n:ece+=n*abs(pred-obs)/len(y)
  result.append({'lower':i/10,'upper':(i+1)/10,'n':n,'pred':pred,'observed':obs})
 return {'ece':float(ece),'bins':result}
def roi(frame):
 if frame.empty:return {'bets':0,'games':0,'hit_rate':None,'roi':None,'ci95':None,'p_one_sided':None,'p_bonferroni_24':None}
 cost=frame.cost.to_numpy();profit=frame.y.to_numpy()-cost;codes,unique=pd.factorize(frame.game_id);n=len(unique)
 cg=np.bincount(codes,weights=cost,minlength=n);pg=np.bincount(codes,weights=profit,minlength=n)
 rng=np.random.default_rng(110428);ix=rng.integers(0,n,(2000,n));v=pg[ix].sum(axis=1)/cg[ix].sum(axis=1);p=(1+int((v<=0).sum()))/2001
 se=np.std(pg,ddof=1)/np.sqrt(n) if n>=2 else np.nan
 pnull=float(student_t.sf(np.mean(pg)/se,n-1)) if n>=2 and se>0 else None
 return {'bets':int(len(frame)),'games':n,'hit_rate':float(frame.y.mean()),'roi':float(profit.sum()/cost.sum()),'ci95':[float(np.quantile(v,.025)),float(np.quantile(v,.975))],'p_one_sided_bootstrap_descriptive':float(p),'p_one_sided_game_cluster_t':pnull,'p_bonferroni_24':min(1.,24*pnull) if pnull is not None else None}
def main():
 markets=pd.read_parquet(HERE/'eligible_markets.parquet');markets=markets[(markets.tier=='historical')&(markets.series=='KXNCAAMBGAME')].copy()
 cache={}
 with (HERE/'candle_results_historical.jsonl').open() as f:
  for line in f:
   r=json.loads(line)
   if not r.get('error'):cache[r['ticker']]=r
 pred=pd.read_parquet(ROOT/'data/cbb/oos_predictions.parquet');pred['game_id']=pred.game_id.astype(str);pred=pred.set_index('game_id');v2=pd.read_parquet(HERE/'cbb_v2_predictions.parquet').set_index('game_id');rows=[];counts={'available_candles':0,'usable_quote':0,'matching_prediction':0,'team_unmatched':0}
 for m in markets.to_dict('records'):
  r=cache.get(m['ticker']);
  if not r:continue
  counts['available_candles']+=1;q=(r.get('prices') or {}).get('last')
  if not q:continue
  b,a=q.get('yes_bid'),q.get('yes_ask')
  if b is None or a is None or not (0<b<=a<1):continue
  if q['end_period_ts']>=int(pd.Timestamp(m['start_utc']).timestamp()):raise ValueError('post-start candle')
  counts['usable_quote']+=1
  if m['game_id'] not in pred.index or m['game_id'] not in v2.index:continue
  g=pred.loc[m['game_id']]
  if isinstance(g,pd.DataFrame):raise ValueError('duplicate game')
  names=lambda side:{key(g[side+'_'+t]) for t in ('name','display','abbr')}
  team=key(m['yes_sub_title']);h=team in names('home');away=team in names('away')
  if h==away:counts['team_unmatched']+=1;continue
  counts['matching_prediction']+=1
  v=v2.loc[m['game_id']];p1=float(g.p_home_win if h else 1-g.p_home_win);hp=float(gt_probability(v.mean_margin,v.sd_margin,0,no_ties=True));p=hp if h else 1-hp
  rows.append({'ticker':m['ticker'],'game_id':m['game_id'],'start_utc':m['start_utc'],'candle_end_ts':q['end_period_ts'],'month':m['start_utc'][:7],'y':int(m['result']=='yes'),'model':p,'v1':p1,'mid':(a+b)/2,'ask':a,'bid':b})
 d=pd.DataFrame(rows)
 if d.empty:raise SystemExit('No usable rows')
 d=d.sort_values('start_utc');d['blend']=np.nan
 for month in sorted(d.month.unique()):
  train=d[d.month<month];test=d.month==month
  if train.game_id.nunique()<100 or train.y.nunique()<2:continue
  clf=LogisticRegression(C=1,max_iter=1000,random_state=110428)
  X=logit(np.clip(train[['model','mid']].to_numpy(),.001,.999));clf.fit(X,train.y)
  d.loc[test,'blend']=clf.predict_proba(logit(np.clip(d.loc[test,['model','mid']].to_numpy(),.001,.999)))[:,1]
 d=d[d.blend.notna()].copy()
 if d.empty:raise SystemExit('No eligible earlier-month blend training')
 for col in ['model','v1','mid','blend','ask']:d[col]=d[col].clip(.001,.999)
 y=d.y.to_numpy();metrics={};by={}
 for col in ['model','v1','mid','ask','blend']:
  b,l=loss(d[col],y);by[col]=(b,l);metrics[col]={'brier':float(b.mean()),'logloss':float(l.mean()),'calibration':calibration(d[col],y)}
 diffs={}
 for col in ['model','v1','blend']:
  diffs[col]={'market_minus_candidate_brier':bootstrap(by['mid'][0]-by[col][0],d.game_id),'market_minus_candidate_logloss':bootstrap(by['mid'][1]-by[col][1],d.game_id)}
 bets=[]
 for r in d.itertuples():
  for side in ('yes','no'):
   ask=r.ask if side=='yes' else 1-r.bid;y1=r.y if side=='yes' else 1-r.y;prob=r.blend if side=='yes' else 1-r.blend
   fee=np.ceil((.07*ask*(1-ask))*100-1e-12)/100
   bets.append({'game_id':r.game_id,'ticker':r.ticker,'side':side,'y':y1,'ask':ask,'prob':prob,'fee':float(fee),'cost':ask+fee+.01,'edge':prob-ask-fee})
 bet=pd.DataFrame(bets);thresholds={str(t):roi(bet[bet.edge>=t/100-1e-12]) for t in (1,3,5,8)}
 pool=roi(bet[(bet.prob>=.75)&(bet.edge>=.01-1e-12)])
 if len(bet[(bet.prob>=.75)&(bet.edge>=.01-1e-12)]):
  z=bet[(bet.prob>=.75)&(bet.edge>=.01-1e-12)];pool['mean_model_ev_on_cost']=float((z.prob-z.cost).sum()/z.cost.sum())
 result={'status':'exposed_development_not_sealed_no_promotion','sport':'cbb','market':'winner','rows':len(d),'games':int(d.game_id.nunique()),'first':d.start_utc.min(),'last':d.start_utc.max(),'counts':counts,'scores':metrics,'paired_game_bootstrap':diffs,'roi_by_edge_cents':thresholds,'pool_75pct':pool,'model':'cbb_v2 residual-form ridge on season-OOS cbb_efficiency_v1 predictions','warning':'retrospective hourly OHLC offers have no depth; not proven fills; model and prior holdouts exposed'}
 (HERE/'development_cbb_winner.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');d.to_parquet(HERE/'development_cbb_winner_rows.parquet',index=False)
 print(json.dumps({'rows':len(d),'games':d.game_id.nunique(),'metrics':{k:{x:y for x,y in v.items() if x!='calibration'} for k,v in metrics.items()},'roi':thresholds},indent=2))
if __name__=='__main__':main()
