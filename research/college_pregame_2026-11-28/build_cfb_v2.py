#!/usr/bin/env python3
"""Strictly prior-week opponent-adjusted CFB score model, 2021–2025."""
from collections import defaultdict
from pathlib import Path
import json,sys
import numpy as np,pandas as pd
from scipy import sparse
from scipy.sparse.linalg import lsqr
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];sys.path.insert(0,str(ROOT))
from models.v2.cfb.games import panel as baseline_panel,COLS as BASECOLS
R=100; PSEUDO=8
M=['expected_m','expected_t','pace','off_diff','def_diff','rest_diff','form3_diff','form5_diff','hfa_team','neutral','rivalry'];T=['expected_t','expected_m','pace','rest_sum','totalform3','totalform5','neutral','rivalry']
def mean(a):return float(np.mean(a)) if a else 0.
def data(years=range(2021,2026)):
 games=[]
 for year in years:
  schedule=pd.read_parquet(HERE/f'cfb_schedule_{year}.parquet');adv=pd.read_parquet(HERE/f'cfb_adv_team_{year}.parquet');adv['game_id']=adv.game_id.astype(str);adv['pos_team_id']=adv.pos_team_id.astype(str);lookup={(r.game_id,r.pos_team_id):r for r in adv.itertuples()}
  for g in schedule.itertuples():
   if g.status!='STATUS_FINAL' or pd.isna(g.home_score) or pd.isna(g.away_score) or not g.game_date:continue
   date=pd.Timestamp(g.game_date).tz_convert('America/Los_Angeles').date().isoformat();teams=[]
   for side in ['home','away']:
    tid=str(getattr(g,side+'_id'));a=lookup.get((str(g.game_id),tid));plays=float(a.scrimmage_plays) if a is not None and pd.notna(a.scrimmage_plays) and 20<=float(a.scrimmage_plays)<=120 else 65.
    teams.append({'id':tid,'abbr':getattr(g,side+'_abbreviation'),'home':side=='home','score':float(getattr(g,side+'_score')),'stats':{'totalOffensivePlays':plays},'plays':plays})
   games.append({'event':str(g.game_id),'date':date,'season':year,'completed':True,'neutral':bool(g.neutral_site),'teams':teams,'odds':[]})
 return sorted(games,key=lambda x:(x['date'],x['event']))
def rate(games,ids,index,prior,prior_pace):
 n=len(ids);valid=[g for g in games if len(g['teams'])==2]
 if not valid:return prior[:n].copy(),prior[n:].copy(),prior_pace.copy(),np.zeros(n)
 h=np.array([index[g['teams'][0]['id']] for g in valid]);a=np.array([index[g['teams'][1]['id']] for g in valid]);m=len(valid)
 rows=np.repeat(np.arange(2*m),2);cols=np.column_stack([np.r_[h,a],n+np.r_[a,h]]).ravel();X=sparse.csr_matrix((np.tile([1.,-1.],2*m),(rows,cols)),shape=(2*m,2*n))
 hh=np.array([g['teams'][0]['score']/g['teams'][0]['plays']-(1.25 if not g['neutral'] else 0)/g['teams'][0]['plays']-.42 for g in valid]);aa=np.array([g['teams'][1]['score']/g['teams'][1]['plays']+(1.25 if not g['neutral'] else 0)/g['teams'][1]['plays']-.42 for g in valid])
 w=np.sqrt(PSEUDO);sol=lsqr(sparse.vstack([X,sparse.eye(2*n)*w],format='csr'),np.r_[hh,aa,w*prior],atol=1e-7,btol=1e-7,iter_lim=150)[0]
 cnt=np.bincount(np.r_[h,a],minlength=n);ps=np.zeros(n)
 for g in valid:
  for t in g['teams']:ps[index[t['id']]]+=t['plays']
 pace=(ps+4*prior_pace)/(cnt+4)
 return sol[:n],sol[n:],pace,cnt
def main():
 gs=data();ids=sorted({t['id'] for g in gs for t in g['teams']});ix={v:i for i,v in enumerate(ids)};n=len(ids)
 rival={frozenset(x['teams']) for x in json.loads((ROOT/'data/ref/rivalries_cfb.json').read_text())['pairs']};base=baseline_panel(gs);base=base.set_index('event');prior=np.zeros(2*n);prior_pace=np.full(n,65.);hist=defaultdict(list);homehist=defaultdict(list);panels=[];forecasts=[];checks=[]
 for season in range(2021,2026):
  sg=[g for g in gs if g['season']==season];groups=defaultdict(list)
  for g in sg:
   week=(pd.Timestamp(g['date'])-pd.Timedelta(days=pd.Timestamp(g['date']).dayofweek)).strftime('%Y-%m-%d');groups[week].append(g)
  before=[]
  for week,today in sorted(groups.items()):
   assert all(g['date']<week for g in before)
   off,defn,pace,count=rate(before,ids,ix,prior,prior_pace);features=[]
   for g in today:
    ht,at=g['teams'];h=ix[ht['id']];a=ix[at['id']];hs=hist[ht['id']];aw=hist[at['id']];asof=max([q['date'] for q in hs+aw],default=None)
    assert asof is None or asof<g['date']
    hp=pace[h];ap=pace[a];expect_h=(.42+off[h]-defn[a])*hp+(1.25 if not g['neutral'] else 0);expect_a=(.42+off[a]-defn[h])*ap-(1.25 if not g['neutral'] else 0)
    hr=min(60,(pd.Timestamp(g['date'])-pd.Timestamp(hs[-1]['date'])).days) if hs else 7;ar=min(60,(pd.Timestamp(g['date'])-pd.Timestamp(aw[-1]['date'])).days) if aw else 7
    row={'event':g['event'],'date':g['date'],'week':week,'season':season,'features_asof':asof,'expected_m':expect_h-expect_a,'expected_t':expect_h+expect_a,'pace':(hp+ap)/2,'off_diff':off[h]-off[a],'def_diff':defn[h]-defn[a],'rest_diff':hr-ar,'rest_sum':hr+ar,'form3_diff':mean([q['m'] for q in hs[-3:]])-mean([q['m'] for q in aw[-3:]]),'form5_diff':mean([q['m'] for q in hs[-5:]])-mean([q['m'] for q in aw[-5:]]),'totalform3':(mean([q['t'] for q in hs[-3:]])+mean([q['t'] for q in aw[-3:]]))/2,'totalform5':(mean([q['t'] for q in hs[-5:]])+mean([q['t'] for q in aw[-5:]]))/2,'hfa_team':sum(homehist[ht['id']])/(len(homehist[ht['id']])+10),'neutral':int(g['neutral']),'rivalry':int(season>=2023 and frozenset([ht['abbr'],at['abbr']]) in rival),'min_games':min(count[h],count[a]),'margin':ht['score']-at['score'],'total':ht['score']+at['score']}
    for col in BASECOLS:row['base_'+col]=base.loc[g['event'],col]
    features.append(row)
   test=pd.DataFrame(features);train=pd.DataFrame(panels)
   if len(train)>=300:
    out=test[['event','date','week','season','features_asof','margin','total']].copy();out['train_max_date']=train.date.max();assert out.train_max_date.max()<week
    for target,columns in [('margin',M),('total',T)]:
     obj=make_pipeline(StandardScaler(),Ridge(alpha=R));obj.fit(train[columns],train[target]);resid=train[target].to_numpy()-obj.predict(train[columns]);pool=np.mean(resid**2);early=train.min_games.to_numpy()<3
     sd0=np.sqrt((np.square(resid[early]).sum()+100*pool)/(early.sum()+100));sd1=np.sqrt((np.square(resid[~early]).sum()+100*pool)/((~early).sum()+100))
     out['mean_'+target]=obj.predict(test[columns]);out['sd_'+target]=np.where(test.min_games<3,sd0,sd1)
     bo=make_pipeline(StandardScaler(),Ridge(alpha=100));bcols=['base_'+c for c in BASECOLS];bo.fit(train[bcols],train[target]);out['v1_mean_'+target]=bo.predict(test[bcols]);out['v1_sd_'+target]=max(1.,float(np.std(train[target]-bo.predict(train[bcols]),ddof=1)))
     if week.startswith('2024-09') and len(checks)<2:
      rng=np.random.default_rng(110428);perm=make_pipeline(StandardScaler(),Ridge(alpha=R));perm.fit(train[columns],rng.permutation(train[target].to_numpy()));q=perm.predict(test[columns]);checks.append({'week':week,'target':target,'correlation_shuffled_predictions_actual':float(np.corrcoef(q,test[target])[0,1]),'rmse_shuffled':float(np.sqrt(np.mean((q-test[target])**2))),'rmse_training_mean':float(np.sqrt(np.mean((float(train[target].mean())-test[target])**2))),'test_games':len(test)})
    forecasts.append(out)
   for g,r in zip(today,features):
    ht,at=g['teams'];mr=r['margin']-r['expected_m'];tr=r['total']-r['expected_t'];hist[ht['id']].append({'date':g['date'],'m':mr,'t':tr});hist[at['id']].append({'date':g['date'],'m':-mr,'t':tr})
    if not g['neutral']:homehist[ht['id']].append(mr)
   panels.extend(features);before.extend(today)
  oo,dd,pp,cc=rate(before,ids,ix,prior,prior_pace);prior=.6*np.r_[oo,dd];prior_pace=65+.6*(pp-65)
 f=pd.DataFrame(panels);p=pd.concat(forecasts,ignore_index=True);f.to_parquet(HERE/'cfb_v2_features.parquet',index=False);p.to_parquet(HERE/'cfb_v2_predictions.parquet',index=False)
 out={'date_asserts':'PASS every feature and prior-week training cutoff','same_day':'PASS all week features computed before outcomes update','market_price':'PASS no odds data is read','shuffle':checks,'upstream':'scrimmage plays only; EPA excluded until vintage proven','unsealed_holdout':'2026 excluded from fit and development evaluation'}
 (HERE/'cfb_leakage_checks.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({'games':len(f),'forecasts':len(p),'by_season':p.groupby('season').size().to_dict(),'leakage_checks':out},indent=2))
if __name__=='__main__':main()
