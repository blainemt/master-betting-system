#!/usr/bin/env python3
"""Evaluate the fixed, already exposed 2026 retrospective replay exactly once."""
import json,re,sys
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import logit
from sklearn.linear_model import LogisticRegression
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'research/cbb'))
from model import gt_probability
from eval_cbb_winner import loss,bootstrap,calibration,roi
from map_markets import games,name_set,key
HERE=Path(__file__).resolve().parent

def main():
 out=HERE/'replay_2026_results.json'
 if out.exists():raise SystemExit('2026 replay already evaluated; refusing second evaluation')
 prices=pd.read_parquet(HERE/'kalshi_pregame_prices.parquet');prices=prices[prices.horizon=='last'];metadata=pd.read_parquet(HERE/'eligible_markets.parquet');data=prices.merge(metadata[['ticker','strike_type']],on='ticker',validate='many_to_one')
 def readpred(p):
  x=pd.read_parquet(HERE/p);x['game_id']=x.game_id.astype(str);return x.drop_duplicates('game_id').set_index('game_id')
 cbbdev=readpred('cbb_v2_predictions.parquet');cbbcur=readpred('cbb_2026_27_replay_forecasts.parquet');cfbcur=readpred('cfb_2026_replay_forecasts.parquet');gm={(g['sport'],str(g['game_id'])):g for g in games()};rows=[];rejected={}
 for m in data.itertuples():
  sport='cbb' if 'AMB' in m.series else 'cfb';family='winner' if m.series.endswith('GAME') else 'spread' if m.series.endswith('SPREAD') else 'total';date=str(m.scheduled_start_utc)[:10]
  phase='development' if date<'2026-08-01' else 'replay_2026'
  if phase=='replay_2026' and date>'2026-11-28':continue
  target=cbbdev if sport=='cbb' and phase=='development' else cbbcur if sport=='cbb' else cfbcur if phase=='replay_2026' else None
  if target is None or str(m.game_id) not in target.index:continue
  bid,ask=m.yes_bid,m.yes_ask
  if not (pd.notna(bid) and pd.notna(ask) and 0<bid<=ask<1):continue
  g=gm.get((sport,str(m.game_id)))
  if not g:continue
  p=target.loc[str(m.game_id)];title=str(m.yes_sub_title);orientation=None
  if family=='total':
   if m.strike_type!='greater' or not re.match(r'^Over\s+[\d.]+\s+points',title,re.I) or pd.isna(m.floor_strike):continue
   probability=float(gt_probability(p.mean_total,p.sd_total,float(m.floor_strike)))
  else:
   team=title if family=='winner' else re.sub(r'\s+wins by\s+(?:over|more than)\s+[-\d.]+\s+points.*$','',title,flags=re.I)
   h=key(team) in name_set(g,'home');a=key(team) in name_set(g,'away')
   if h==a:
    rejected['unmatched_team']=rejected.get('unmatched_team',0)+1;continue
   direction=1 if h else -1
   if family=='winner':
    home_probability=float(gt_probability(p.mean_margin,p.sd_margin,0,no_ties=True));probability=home_probability if h else 1-home_probability
   else:
    if m.strike_type!='greater' or pd.isna(m.floor_strike) or team==title:continue
    number=re.search(r'wins by\s+(?:over|more than)\s+([-\d.]+)',title,re.I)
    if not number or abs(float(number.group(1))-float(m.floor_strike))>1e-9:continue
    probability=float(gt_probability(direction*p.mean_margin,p.sd_margin,float(m.floor_strike),no_ties=True))
  rows.append({'sport':sport,'family':family,'phase':phase,'game_id':str(m.game_id),'ticker':m.ticker,'start_utc':m.scheduled_start_utc,'model':float(np.clip(probability,.001,.999)),'bid':float(bid),'ask':float(ask),'mid':float((bid+ask)/2),'y':int(m.result=='yes')})
 d=pd.DataFrame(rows);d['blend']=np.nan;fitinfo={}
 for family in ('winner','spread','total'):
  train=d[(d.sport=='cbb')&(d.family==family)&(d.phase=='development')];test=(d.sport=='cbb')&(d.family==family)&(d.phase=='replay_2026')
  if train.game_id.nunique()<100 or train.y.nunique()<2:fitinfo[family]={'status':'unavailable','prior_games':int(train.game_id.nunique()),'rows':len(train)};continue
  clf=LogisticRegression(C=1,max_iter=1000,random_state=110428);clf.fit(logit(np.clip(train[['model','mid']].to_numpy(),.001,.999)),train.y)
  if test.any():d.loc[test,'blend']=clf.predict_proba(logit(np.clip(d.loc[test,['model','mid']].to_numpy(),.001,.999)))[:,1]
  fitinfo[family]={'status':'fit','prior_games':int(train.game_id.nunique()),'rows':len(train),'intercept':float(clf.intercept_[0]),'coefficients':clf.coef_[0].tolist()}
 report={}
 for sport in ('cfb','cbb'):
  report[sport]={}
  for family in ('winner','spread','total'):
   f=d[(d.sport==sport)&(d.family==family)&(d.phase=='replay_2026')].copy()
   if f.empty:report[sport][family]={'status':'no_usable_pregame_price_or_forecast','rows':0,'games':0};continue
   for col in ('model','mid','ask'):f[col]=f[col].clip(.001,.999)
   scores={};losses={}
   for name in ('model','mid','ask','blend'):
    if f[name].isna().any():scores[name]=None;continue
    b,l=loss(f[name],f.y);losses[name]=(b,l);scores[name]={'brier':float(b.mean()),'logloss':float(l.mean()),'calibration':calibration(f[name],f.y)}
   diff={}
   for name in ('model','blend'):
    if name in losses:diff[name]={'market_minus_candidate_brier':bootstrap(losses['mid'][0]-losses[name][0],f.game_id),'market_minus_candidate_logloss':bootstrap(losses['mid'][1]-losses[name][1],f.game_id)}
   probname='blend' if scores['blend'] is not None else 'model';bets=[]
   for r in f.itertuples():
    for side in ('yes','no'):
     p=getattr(r,probname) if side=='yes' else 1-getattr(r,probname);a=r.ask if side=='yes' else 1-r.bid;y=r.y if side=='yes' else 1-r.y;mid=r.mid if side=='yes' else 1-r.mid;fee=np.ceil(100*.07*a*(1-a)-1e-12)/100
     bets.append({'game_id':r.game_id,'ticker':r.ticker,'side':side,'y':y,'ask':a,'prob':p,'fee':fee,'cost':a+fee+.01,'edge':p-a-fee,'gap':p-mid})
   bet=pd.DataFrame(bets);thresholds={str(t):roi(bet[bet.edge>=t/100-1e-12]) for t in (1,3,5,8)}
   pool=bet[(bet.prob>=.75)&(bet.edge>0)];poolstats=roi(pool)
   poolstats['qualify_plus_one_cent']=int((pool.edge>=.01-1e-12).sum());poolstats['gap_ge_8_points_flagged']=int((pool.gap>=.08).sum());poolstats['mean_model_ev_on_cost']=float((pool.prob-pool.cost).sum()/pool.cost.sum()) if len(pool) else None
   report[sport][family]={'status':'exposed_retrospective_no_promotion','rows':len(f),'games':int(f.game_id.nunique()),'first':f.start_utc.min(),'last':f.start_utc.max(),'scores':scores,'paired_game_bootstrap':diff,'roi_probability_source':probname,'roi_limitation':'nominal model probability is not validated calibration' if probname=='model' else 'historically fit blend, retrospective quote; no fill depth','roi_by_edge_cents':thresholds,'pool_75pct':poolstats if probname=='blend' else None}
 result={'status':'NOT_GO: exposed retrospective data, no committed prequote custody or sealed season','rejected':rejected,'cbb_prior_fit':fitinfo,'markets':report,'promotion':{'all':'not promoted','reason':'R383 committed prequote custody and genuinely sealed holdout absent; CFB lacks prior-season Kalshi blend training'},'assumptions':['displayed hourly candle closing offers, no depth or fill proof','NO ask inferred as 1 minus YES bid','rounded per-contract taker fee plus one cent charged per contract, and one cent minimum selection threshold','game-clustered 2000-replicate percentile bootstrap','Bonferroni factor 24 across 6 cells and 4 thresholds; p uses one-sided game-cluster t test']}
 tmp=HERE/'replay_2026_rows.tmp.parquet';d.to_parquet(tmp,index=False);tmp.replace(HERE/'replay_2026_rows.parquet')
 with out.open('x') as fp:fp.write(json.dumps(result,indent=2,allow_nan=False)+'\n')
 print(json.dumps({s:{m:{'rows':q['rows'],'games':q['games'],'status':q['status']} for m,q in x.items()} for s,x in report.items()},indent=2))
if __name__=='__main__':main()
