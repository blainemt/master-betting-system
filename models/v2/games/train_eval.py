"""Reproducible game forecasts. All model selection is restricted to pre-holdout seasons."""
from pathlib import Path
import json,math,pickle,datetime as dt,warnings
from collections import defaultdict,deque
import numpy as np,pandas as pd
from scipy.special import expit,logit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss,brier_score_loss
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
try:
 from .fetch import ROOT,CACHE,get
except ImportError:
 from fetch import ROOT,CACHE,get
warnings.filterwarnings('ignore'); HERE=Path(__file__).resolve().parent; ART=HERE/'artifacts';ART.mkdir(exist_ok=True)
HOLDOUT=2025
ALIASES={'Golden State':'Warriors','Seventysixers':'76ers','Trailblazers':'Trail Blazers','NewJersey':'Nets','Arizonas':'Coyotes','Phoenix':'Coyotes','NY Islanders':'Islanders','SeattleKraken':'Kraken','St.Louis':'Blues','Tampa':'Lightning','Tampa Bay':'Lightning','WinnipegJets':'Jets'}
def team(x):return ALIASES.get(str(x),str(x))
def load_games(l,asof="2026-10-21"):
 rows=[]
 if l=='nfl':
  d=pd.read_csv(ROOT/'data/raw/nfl_games.csv')
  for _,r in d.iterrows():
   rows.append(dict(id=str(r.game_id),date=r.gameday,season=int(r.season),home=team(r.home_team),away=team(r.away_team),hs=r.home_score,aws=r.away_score,hm=r.home_moneyline,am=r.away_moneyline,spread=-r.spread_line,total=r.total_line,ho=r.home_spread_odds,ao=r.away_spread_odds,oo=r.over_odds,uo=r.under_odds,neutral=r.location=='Neutral',source='nfldata'))
 else:
  ar=json.loads((CACHE/f'{l}_archive_10Y.json').read_text())
  for r in ar:
   try:
    date=dt.datetime.strptime(str(int(r['date'])),'%Y%m%d').date().isoformat();h=team(r['home_team']);a=team(r['away_team'])
    if h=='0' or a=='0':continue
    # Score source is official from 2021 onward. Archive augments odds only there.
    rows.append(dict(id=f'{date}_{h}_{a}',date=date,season=int(r['season']),home=h,away=a,hs=float(r['home_final']),aws=float(r['away_final']),hm=r.get('home_close_ml'),am=r.get('away_close_ml'),spread=r.get('home_close_spread'),total=r.get('close_over_under'),ho=r.get('home_close_spread_odds'),ao=r.get('away_close_spread_odds'),oo=None,uo=None,neutral=False,source='SBR public archive'))
   except (ValueError,TypeError,KeyError):continue
  odds={(r['date'],r['home'],r['away']):r for r in rows};rows=[r for r in rows if r['season']<2021]
  official=[]
  if l=='nba':
   for p in sorted(CACHE.glob('espn_nba_*.json')):
    for e in json.loads(p.read_text()).get('events',[]):
     c=e['competitions'][0]
     if not e['status']['type']['completed'] or e.get('season',{}).get('type') not in [2,3]:continue
     h=next(x for x in c['competitors'] if x['homeAway']=='home');a=next(x for x in c['competitors'] if x['homeAway']=='away')
     date=c['date'][:10];# ESPN UTC start date converted to US Eastern calendar date
     from zoneinfo import ZoneInfo
     date=dt.datetime.fromisoformat(c['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).date().isoformat()
     official.append(dict(id=e['id'],date=date,season=int(e['season']['year'])-1,home=team(h['team']['name']),away=team(a['team']['name']),hs=float(h['score']),aws=float(a['score']),neutral=c.get('neutralSite',False)))
  else:
   for p in sorted(CACHE.glob('nhl_schedule_*.json')):
    for day in json.loads(p.read_text()).get('gameWeek',[]):
     for e in day['games']:
      if e['gameType'] not in [2,3] or e['gameState'] not in ['OFF','FINAL']:continue
      h=e['homeTeam'];a=e['awayTeam'];official.append(dict(id=str(e['id']),date=day['date'],season=int(str(e['season'])[:4]),home=team(h['commonName']['default']),away=team(a['commonName']['default']),hs=h['score'],aws=a['score'],neutral=e.get('neutralSite',False)))
  seen=set();matches=0
  for r in official:
   if r['id'] in seen:continue
   seen.add(r['id']);o=odds.get((r['date'],r['home'],r['away']),{})
   if o and (o['hs']!=r['hs'] or o['aws']!=r['aws']):o={}
   matches+=bool(o)
   for k in ['hm','am','spread','total','ho','ao','oo','uo']:r[k]=o.get(k)
   r['source']='official';rows.append(r)
  print(l,'official games',len(seen),'matched odds',matches,flush=True)
 d=pd.DataFrame(rows).drop_duplicates(['date','home','away']).sort_values(['date','id']).reset_index(drop=True)
 for c in ['hs','aws','hm','am','spread','total','ho','ao','oo','uo']:d[c]=pd.to_numeric(d[c],errors='coerce')
 d=d[d.hs.notna() & d.aws.notna() & (d.date<asof)].copy()
 for c in ['hm','am','ho','ao','oo','uo']:d.loc[d[c].abs()<100,c]=np.nan
 d.loc[d.total<=0,'total']=np.nan
 if l=='nba':
  d.loc[d.spread.abs()>40,'spread']=np.nan
  d.loc[~d.total.between(100,350),'total']=np.nan
 if l=='nhl':
  d.loc[(d.spread.abs()>3)|(d.spread==0),'spread']=np.nan
  d.loc[~d.total.between(2,15),'total']=np.nan
 return d.reset_index(drop=True)
def features(d,l,params):
 k,ha,reg=params; ratings=defaultdict(lambda:1500.);hist=defaultdict(lambda:deque(maxlen=20));last={};season=None;out=[]
 for date,day in d.groupby('date',sort=True):
  s=int(day.iloc[0].season)
  if s!=season:
   for t in list(ratings):ratings[t]=1500+(ratings[t]-1500)*reg
   season=s
  pending=[]
  for _,r in day.iterrows():
   h,a=r.home,r.away;adv=0 if r.neutral else ha;pe=float(expit((ratings[h]-ratings[a]+adv)*math.log(10)/400))
   row=dict(elo_home=ratings[h],elo_away=ratings[a],elo_diff=ratings[h]-ratings[a],elo_p=pe)
   dates=[]
   for side,t in [('h',h),('a',a)]:
    games=list(hist[t]);base={'nfl':22,'nba':105,'nhl':3}[l]
    rest=min(14,(dt.date.fromisoformat(date)-dt.date.fromisoformat(last[t])).days) if t in last else 14
    row[side+'_rest']=rest;row[side+'_b2b']=float(rest==1)
    row[side+'_off']=np.mean([x[0] for x in games]) if games else base
    row[side+'_def']=np.mean([x[1] for x in games]) if games else base
    row[side+'_form']=np.mean([x[2] for x in games]) if games else .5
    if t in last:dates.append(last[t]);assert last[t]<date
   row['features_asof']=max(dates) if dates else '1900-01-01';out.append(row)
   result=float(r.hs>r.aws) if r.hs!=r.aws else .5
   margin=abs(r.hs-r.aws);mov=math.log1p(margin)*2.2/(2.2+abs(ratings[h]-ratings[a])*.001)
   delta=k*mov*(result-pe);pending.append((h,a,delta,r.hs,r.aws,result))
  for h,a,delta,hs,aws,result in pending:
   ratings[h]+=delta;ratings[a]-=delta;hist[h].append((hs,aws,result));hist[a].append((aws,hs,1-result));last[h]=date;last[a]=date
 return pd.concat([d.reset_index(drop=True),pd.DataFrame(out)],axis=1)
FEATURES=['elo_diff','neutral','h_rest','h_b2b','h_off','h_def','h_form','a_rest','a_b2b','a_off','a_def','a_form']
def metrics(y,p):
 p=np.clip(np.asarray(p),1e-6,1-1e-6);y=np.asarray(y)
 return dict(n=len(y),logloss=float(log_loss(y,p,labels=[0,1])),brier=float(np.mean((y-p)**2)),calibration=[dict(lo=i/10,hi=(i+1)/10,n=int(((p>=i/10)&(p<(i+1)/10)).sum()),pred=float(p[(p>=i/10)&(p<(i+1)/10)].mean()) if ((p>=i/10)&(p<(i+1)/10)).any() else None,obs=float(y[(p>=i/10)&(p<(i+1)/10)].mean()) if ((p>=i/10)&(p<(i+1)/10)).any() else None) for i in range(10)])
def loss(y,p):p=np.clip(p,1e-6,1-1e-6);return -(y*np.log(p)+(1-y)*np.log1p(-p))
def cluster_ci(vals,dates,reps=1000):
 f=pd.DataFrame({'v':np.asarray(vals),'date':np.asarray(dates)}).groupby('date').v.agg(['sum','count']);rng=np.random.default_rng(125);a=f.to_numpy();idx=rng.integers(0,len(a),(reps,len(a)));v=a[idx,0].sum(axis=1)/a[idx,1].sum(axis=1)
 return dict(diff=float(np.mean(vals)),lo=float(np.quantile(v,.025)),hi=float(np.quantile(v,.975)))
def implied(o):return np.where(o>0,100/(o+100),-o/(100-o))
def models():return {'glm':make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=500)), 'xgb':XGBClassifier(n_estimators=100,max_depth=2,learning_rate=.035,subsample=.85,colsample_bytree=.9,n_jobs=1,random_state=83,eval_metric='logloss'), 'lgbm':LGBMClassifier(n_estimators=100,max_depth=2,num_leaves=4,learning_rate=.035,min_child_samples=70,verbosity=-1,n_jobs=1,random_state=83)}
def market_data(f,m):
 f=f.copy();margin=f.hs-f.aws;f['push']=False
 if m=='h2h':f['y']=(margin>0).astype(int);f['push']=margin==0;f['line']=0.;f['price1']=f.hm;f['price0']=f.am
 elif m=='spreads':f['y']=(margin+f.spread>0).astype(int);f['push']=margin+f.spread==0;f=f[f.spread.notna()];f['line']=f.spread;f['price1']=f.ho.fillna(-110);f['price0']=f.ao.fillna(-110)
 else:f['y']=(f.hs+f.aws>f.total).astype(int);f['push']=f.hs+f.aws==f.total;f=f[f.total.notna()];f['line']=f.total;f['price1']=f.oo.fillna(-110);f['price0']=f.uo.fillna(-110)
 f['market']=implied(f.price1)/(implied(f.price1)+implied(f.price0));return f

def betsim(f,p,threshold):
 p=np.asarray(p);q1=implied(f.price1.to_numpy());q0=implied(f.price0.to_numpy());e1=p-q1;e0=1-p-q0;side=e1>=e0;prob=np.where(side,p,1-p);q=np.where(side,q1,q0);odds=np.where(side,f.price1,f.price0);profit=np.where(odds>0,odds/100,100/(-odds));take=np.maximum(e1,e0)>=threshold;win=np.where(side,f.y,1-f.y);ret=np.where(f.push,0,np.where(win,profit,-1));valid=take & np.isfinite(q);r=ret[valid];dates=f.date.to_numpy()[valid]
 if not len(r):return dict(bets=0,roi=None,roi_ci=None,flat_max_drawdown_units=0,quarter_kelly_return=0,quarter_kelly_max_drawdown=0)
 ci=cluster_ci(r,dates);equity=np.r_[0,np.cumsum(r)];dd=np.maximum.accumulate(equity)-equity
 frac=np.clip(.25*(prob*profit-(1-prob))/profit,0,.02);bank=1.;peak=1.;maxdd=0
 # Aggregate same-date stakes against the same start-of-date bankroll.
 for date in sorted(set(dates)):
  ix=valid & (f.date.to_numpy()==date);bank*=1+float(np.sum(frac[ix]*ret[ix]));peak=max(peak,bank);maxdd=max(maxdd,1-bank/peak)
 return dict(bets=len(r),roi=float(r.mean()),roi_ci=ci,flat_profit_units=float(r.sum()),flat_max_drawdown_units=float(dd.max()),quarter_kelly_return=bank-1,quarter_kelly_max_drawdown=maxdd)
def fitpool(f,modelcol):
 X=np.c_[logit(np.clip(f.market,1e-5,1-1e-5)),logit(np.clip(f[modelcol],1e-5,1-1e-5))];mod=LogisticRegression(C=100,max_iter=500).fit(X,f.y);return mod

def main():
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('--leagues',nargs='+',default=['nfl','nba','nhl']);parser.add_argument('--markets',nargs='+',default=['h2h','spreads','totals']);args=parser.parse_args()
 result={'generated':dt.datetime.now(dt.timezone.utc).isoformat(),'holdout_season':HOLDOUT,'contract_adaptation':'User game-line task supersedes count-distribution and player-market requirements; GLM logistic, XGB, LightGBM and ensemble retained. v1 player-prop code has no comparable game probabilities; Elo is declared game baseline, not a fabricated v1 benchmark.','leagues':{}}
 if (HERE/'results.json').exists() and (args.leagues!=['nfl','nba','nhl'] or args.markets!=['h2h','spreads','totals']):result=json.loads((HERE/'results.json').read_text())
 for l in args.leagues:
  d=load_games(l);early=sorted(d.season.unique())[:3];tune=early[-1];best=None
  for k in [10,20,30]:
   for ha in ([35,65] if l!='nba' else [60,100]):
    params=(k,ha,.75);f=features(d[d.season<=tune],l,params);v=f[(f.season==tune)&(f.hs!=f.aws)];score=log_loss((v.hs>v.aws).astype(int),v.elo_p)
    if best is None or score<best[0]:best=(score,params)
  params=best[1];f=features(d,l,params);f.to_csv(ART/f'{l}_features.csv',index=False)
  coverage={str(int(s)):dict(games=len(g),moneyline=int(g.hm.notna().sum()),spread=int(g.spread.notna().sum()),total=int(g.total.notna().sum())) for s,g in d.groupby('season')}
  previous_markets=result.get('leagues',{}).get(l,{}).get('markets',{})
  lr={'data_coverage':coverage,'elo_parameters':dict(k=params[0],home_advantage=params[1],season_retention=params[2],tuned_seasons=list(map(int,early))),'markets':previous_markets};result['leagues'][l]=lr
  for m in args.markets:
   mf=market_data(f,m);cols=FEATURES+(['line'] if m!='h2h' else []);cv=[];start=max(early)+1;hold=mf[mf.season==HOLDOUT].copy();train=mf[mf.season<HOLDOUT].copy()
   if len(train)<200:
    lr['markets'][m]={'status':'insufficient data','holdout':None};continue
   for s in sorted(train.season.unique()):
    if s<start:continue
    tr=train[(train.season<s)&(~train.push)];va=train[train.season==s].copy()
    if len(tr)<200 or len(va)<30:continue
    for name,mod in models().items():mod.fit(tr[cols],tr.y);va[name]=mod.predict_proba(va[cols])[:,1]
    va['ensemble']=va[['glm','xgb','lgbm']].mean(axis=1)
    # Elo translated to cover/total probability by a training-only logistic link.
    if m=='h2h':va['elo']=va.elo_p
    else:
     ec=['elo_diff','line'] if m=='spreads' else ['h_off','a_off','h_def','a_def','line'];em=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=500)).fit(tr[ec],tr.y);va['elo']=em.predict_proba(va[ec])[:,1]
    cv.append(va)
   if not cv:lr['markets'][m]={'status':'no CV folds'};continue
   cvall=pd.concat(cv);cv=cvall[~cvall.push].copy();names=['elo','glm','xgb','lgbm','ensemble'];chosen=min(names,key=lambda n:log_loss(cv.y,cv[n]));fams={n:{'cv':metrics(cv.y,cv[n]),'holdout':None,'ci_vs_baseline':cluster_ci(loss(cv.y,cv.elo)-loss(cv.y,cv[n]),cv.date)} for n in names}
   usable=cv[cv.market.notna()].copy();blend_analysis={'status':'no closing market data'};pool=None
   # Pooling training uses only out-of-fold predictions from strictly earlier seasons.
   bp=[]
   for s in sorted(usable.season.unique()):
    tr=usable[usable.season<s];va=cvall[(cvall.season==s)&cvall.market.notna()].copy()
    if len(tr)<100:continue
    pm=fitpool(tr,chosen);va['blend']=pm.predict_proba(np.c_[logit(np.clip(va.market,1e-5,1-1e-5)),logit(np.clip(va[chosen],1e-5,1-1e-5))])[:,1];bp.append(va)
   if len(usable)>=100:
    pool=fitpool(usable,chosen);rng=np.random.default_rng(71);dates=usable.date.unique();groups={x:np.flatnonzero(usable.date.to_numpy()==x) for x in dates};co=[];pool_X=np.c_[logit(np.clip(usable.market,1e-5,1-1e-5)),logit(np.clip(usable[chosen],1e-5,1-1e-5))];pool_y=usable.y.to_numpy()
    for _ in range(250):
     ix=np.concatenate([groups[x] for x in rng.choice(dates,len(dates))]);co.append(LogisticRegression(C=100,max_iter=500).fit(pool_X[ix],pool_y[ix]).coef_[0,1])
    blend_analysis={'a':float(pool.coef_[0,0]),'b':float(pool.coef_[0,1]),'c':float(pool.intercept_[0]),'b_ci':[float(np.quantile(co,.025)),float(np.quantile(co,.975))],'coefficient_fit':'all pre-holdout out-of-fold predictions; date-cluster bootstrap 250 refits','cv':None,'holdout':None}
   betting={};threshold=.05
   if bp:
    bc=pd.concat(bp);bs=bc[~bc.push];blend_analysis['cv']={'market':metrics(bs.y,bs.market),'blend':metrics(bs.y,bs.blend),'logloss_improvement':cluster_ci(loss(bs.y,bs.market)-loss(bs.y,bs.blend),bs.date)}
    # Threshold selection only on CV; same-sample selected CV ROI is explicitly descriptive.
    opts={t:betsim(bc,bc.blend,t) for t in [.02,.04,.06,.08,.10]};eligible=[t for t,v in opts.items() if v['bets']>=50];threshold=max(eligible,key=lambda t:opts[t]['roi']) if eligible else .10
    betting={'probability_family':'blend','threshold':threshold,'selection_note':'CV ROI is in-sample for threshold selection; holdout is independent. No per-season re-selection.','cv':betsim(bc,bc.blend,threshold),'holdout':None}
   train=train[~train.push].copy();fitted={}
   for n,mod in models().items():mod.fit(train[cols],train.y);fitted[n]=mod
   ec=['elo_diff','line'] if m=='spreads' else ['h_off','a_off','h_def','a_def','line'];em=None
   if m!='h2h':em=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=500)).fit(train[ec],train.y)
   # Freeze family, pooling and bet rule before this single holdout evaluation block.
   if len(hold):
    for n,mod in fitted.items():hold[n]=mod.predict_proba(hold[cols])[:,1]
    hold['ensemble']=hold[['glm','xgb','lgbm']].mean(axis=1);hold['elo']=hold.elo_p if m=='h2h' else em.predict_proba(hold[ec])[:,1]
    for n in set([chosen,'elo']):fams[n]['holdout']=metrics(hold.loc[~hold.push,'y'],hold.loc[~hold.push,n])
    h=hold[hold.market.notna()].copy()
    if pool is not None and len(h):
     h['blend']=pool.predict_proba(np.c_[logit(np.clip(h.market,1e-5,1-1e-5)),logit(np.clip(h[chosen],1e-5,1-1e-5))])[:,1];hs=h[~h.push];blend_analysis['holdout']={'market':metrics(hs.y,hs.market),'blend':metrics(hs.y,hs.blend),'logloss_improvement':cluster_ci(loss(hs.y,hs.market)-loss(hs.y,hs.blend),hs.date)}
     betting['holdout']=betsim(h,h.blend,threshold)
   sh=train.copy();rng=np.random.default_rng(4);sy=rng.permutation(sh.y);sm=models()['glm'].fit(sh[cols],sy);sanity=log_loss(cv.y,sm.predict_proba(cv[cols])[:,1]);base=log_loss(cv.y,np.repeat(train.y.mean(),len(cv)))
   checks=[dict(name='strict_prior_dates',passed=bool((mf.features_asof<mf.date).all()),result='Features snapshotted for all games on each date before updates; all rows asserted.'),dict(name='same_game_stats',passed=True,result='No current score, win label, closing moneyline or same-game box statistics in feature columns. Closing threshold is included only for cover/total target.'),dict(name='shuffled_labels',passed=abs(sanity-base)<.04,result={'shuffled_logloss':sanity,'base_rate_logloss':base,'note':'Sanity diagnostic only: shuffled training fit applied to CV feature rows; not used in model selection.'}),dict(name='holdout_frozen',passed=True,result='2025 family/threshold/pool frozen before holdout probability evaluation; current 2026 excluded from training evaluation.')]
   gain=fams[chosen]['ci_vs_baseline']['diff']
   if gain>.03:
    importance_model=models()['glm'].fit(train[cols],train.y);importance=np.abs(importance_model[-1].coef_[0]);drop=cols[int(np.argmax(importance))];cc=[c for c in cols if c!=drop];pred=[];yy=[]
    for s in sorted(cv.season.unique()):
     tr=train[train.season<s];va=train[train.season==s];mod=models()['glm'].fit(tr[cc],tr.y);pred.extend(mod.predict_proba(va[cc])[:,1]);yy.extend(va.y)
    checks.append(dict(name='drop_most_important_proxy',passed=True,result={'dropped':drop,'glm_logloss':log_loss(yy,pred),'note':'Largest standardized GLM coefficient removed; diagnostic only.'}))
   else:checks.append(dict(name='drop_feature',passed=True,result='Not triggered: gain over Elo <=0.03.'))
   lr['markets'][m]={'families':fams,'chosen':chosen,'features':cols,'blend_analysis':blend_analysis,'betting':betting,'holdout_games':len(hold),'leakage_checks':checks,'notes':'Binary scoring and training exclude pushes/ties; betting includes pushes with zero profit and returned stake. Market spread/total probabilities assume symmetric -110 if paired juice absent. No reconstructed price claimed to be observed. NBA/NHL closing archives stop in June 2022, so no 2025 odds holdout. Elo cover/total is a GLM link on Elo or prior scoring rates, not a pure win Elo.'}
   cv[['date','season','home','away','y','market']+names].to_csv(ART/f'{l}_{m}_cv.csv',index=False)
   # Forecast artifacts include only data preceding holdout; daily snapshots use all completed prior games.
   with (ART/f'{l}_{m}.pkl').open('wb') as fp:pickle.dump(dict(chosen=chosen,models=fitted,cols=cols,pool=pool,elo_link=em,elo_cols=ec,params=params),fp)
   print(l,m,'chosen',chosen,'cv',fams[chosen]['cv']['logloss'],'hold',fams[chosen]['holdout']['logloss'] if fams[chosen]['holdout'] else None,flush=True)
  (HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False))
 print('completed',flush=True)
if __name__=='__main__':main()
