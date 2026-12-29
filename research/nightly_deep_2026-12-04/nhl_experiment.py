#!/usr/bin/env python3
"""NHL goalie-out outcome-only chronological factor test; no orders or live writes."""
import collections,datetime as dt,gzip,json,math,sys,hashlib
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np,pandas as pd
from scipy.special import expit
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;C=O/'nhl_pbp_cache';PT=ZoneInfo('America/Los_Angeles'); rng=np.random.default_rng(20261204)
from nhl_pbp_common import blank, game_extract
files=sorted(C.glob('*.json.gz'));games=[];errors=[]
manifest=[{'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in files]
with gzip.open(O/'nhl_pbp_manifest.json.gz','wt') as f:json.dump(manifest,f,separators=(',',':'))
for p in files:
 try:
  z=game_extract(p)
  if z:games.append(z)
 except (ValueError,KeyError,TypeError,OSError) as e:errors.append([p.name,type(e).__name__,str(e)[:200]])
games.sort(key=lambda g:(g['date'],g['start'],g['id']));history=collections.defaultdict(blank);league=blank();features=[];last_date={};league_last=None
def feat(team,opp):
 v=history[team];o=history[opp]
 if v['games']<10 or o['games']<10 or not league['pulls'] or not league['two_opp'] or not league['own_secs'] or not league['opp_secs']:return None
 lt=league['pull_time']/league['pulls'];lr=league['two_pull']/league['two_opp'];la=league['against']/(league['own_secs']/60);lf=league['en_scored']/(league['opp_secs']/60)
 def params(q):
  t=(q['pull_time']+20*lt)/(q['pulls']+20);r=(q['two_pull']+20*lr)/(q['two_opp']+20);ga=(q['against']+20*la)/(q['own_secs']/60+20);gf=(q['en_scored']+20*lf)/(q['opp_secs']/60+20);return t,r,ga,gf
 t,r,ga,_=params(v);_,_,_,oppf=params(o);return [t,r,ga,oppf,t*oppf]
for date,day in __import__('itertools').groupby(games,key=lambda g:g['date']):
 batch=list(day)
 for g in batch:
  hv=feat(g['home_id'],g['away_id']);av=feat(g['away_id'],g['home_id'])
  if hv is not None and av is not None:features.append({k:g[k] for k in ('id','season','date','start','home','away','home_id','away_id','home_score','away_score','leader17')}|{'home_vec':hv,'away_vec':av,'prior_home_games':history[g['home_id']]['games'],'prior_away_games':history[g['away_id']]['games'],'home_history_through':last_date.get(g['home_id']),'away_history_through':last_date.get(g['away_id']),'league_history_through':league_last})
 for g in batch:
  for tid,s in g['stats'].items():
   s['games']=1
   for k,val in s.items():history[tid][k]+=val;league[k]+=val
   last_date[tid]=date
 league_last=date
assert all(g['home_history_through']<g['date'] and g['away_history_through']<g['date'] and g['league_history_through']<g['date'] for g in features)
coverage={'cache_files':len(files),'parsed_games':len(games),'parse_errors':errors,'by_season':dict(collections.Counter(str(g['season']) for g in games)),'feature_games_by_season':dict(collections.Counter(str(g['season']) for g in features)),'invalid_late_events':sum(g['invalid_late_events'] for g in games),'dates':{str(y):[min(g['date'] for g in games if g['season']==y),max(g['date'] for g in games if g['season']==y)] for y in sorted({g['season'] for g in games})},'note':'Game-date histories strictly earlier; period-3 event states carried at most 30 seconds. Team-history proxy; no coach identity in PBP cache.'}
with gzip.open(O/'nhl_features.json.gz','wt') as f:json.dump({'coverage':coverage,'games':features},f,separators=(',',':'))
train=[g for g in features if g['season'] in (2023,2024)];valid=[g for g in features if g['season']==2025];test=[g for g in features if g['season']==2026]
if len(train)<100 or len(valid)<30 or len(test)<20:
 (O/'experiment_results.json').write_text(json.dumps({'coverage':coverage,'status':'insufficient chronological coverage; no coefficient, inference, forward freeze or promotion'},indent=2)+'\n');sys.exit(0)
names=['pull_time','pull_two','own_EN_against','opp_EN_for','pull_time_x_opp_EN_for']
def vector(g,market,selected='home'):
 h=np.array(g['home_vec']);a=np.array(g['away_vec']);return (h+a if market=='total' else (h-a)*(1 if selected=='home' else -1))
def training(games,market):
 X=[];Y=[];date=[];gid=[]
 for g in games:
  h=g['home_score'];a=g['away_score']
  if market=='spread':
   for side in ('home','away'):
    for line in (1.5,2.5):X.append([line,*vector(g,market,side),int(side=='home')]);Y.append(int((h-a if side=='home' else a-h)>line));date.append(g['date']);gid.append(g['id'])
  else:
   for line in np.arange(1.5,11.,1.):X.append([line,*vector(g,market)]);Y.append(int(h+a>line));date.append(g['date']);gid.append(g['id'])
 return np.array(X,float),np.array(Y,int),np.array(date),np.array(gid)
def coefficient_bootstrap(x,y,p,ids,coef,draws=10000):
 # One-step cluster bootstrap: refit influence approximated at the penalized MLE.
 # This is not an exact full refit bootstrap; retain the deviation in the report.
 X=np.column_stack([np.ones(len(x)),x]);W=p*(1-p);pen=np.eye(X.shape[1]);pen[0,0]=0;hinv=np.linalg.pinv((X.T*W)@X+pen);groups={}
 for i,k in enumerate(ids):groups.setdefault(k,np.zeros(X.shape[1]));groups[k]+=X[i]*(y[i]-p[i])
 scores=np.stack([groups[k] for k in sorted(groups)]);n=len(scores)
 if n<2:return None,None
 b=np.empty((draws,len(coef)));center=scores.sum(axis=0)
 for i in range(draws):
  count=np.bincount(rng.integers(n,size=n),minlength=n);b[i]=coef+(count@scores-center)@hinv.T
 ci=np.quantile(b,[.025,.975],axis=0).T;pv=[min(1.,2*min((int(np.sum(b[:,j]<=0))+1)/(draws+1),(int(np.sum(b[:,j]>=0))+1)/(draws+1))) for j in range(b.shape[1])]
 return ci,pv
models={};modeldata={}
for market in ('spread','total'):
 X,y,dates,ids=training(train,market);ncont=6;mean=X[:,:ncont].mean(0);sd=X[:,:ncont].std(0);sd[sd<1e-10]=1;xx=X.copy();xx[:,:ncont]=(xx[:,:ncont]-mean)/sd
 model=LogisticRegression(C=1,penalty='l2',solver='lbfgs',max_iter=2000).fit(xx,y);bidx=([0,6] if market=='spread' else [0]);base=LogisticRegression(C=1,penalty='l2',solver='lbfgs',max_iter=2000).fit(xx[:,bidx],y);p=model.predict_proba(xx)[:,1];coef=np.r_[model.intercept_,model.coef_[0]];gd,gp=coefficient_bootstrap(xx,y,p,ids,coef);dd,dp=coefficient_bootstrap(xx,y,p,dates,coef);names0=['intercept','strike']+names+(['selected_home'] if market=='spread' else [])
 cs={nm:{'coefficient':float(c),'game_ci95':gd[i].tolist(),'date_ci95':dd[i].tolist(),'game_bootstrap_p':gp[i],'date_bootstrap_p':dp[i]} for i,(nm,c) in enumerate(zip(names0,coef))}
 models[market]=(model,base,mean,sd,bidx)
 modeldata[market]={'training_games':len(train),'training_rows':len(y),'coefficients':cs,'scaler_mean':mean.tolist(),'scaler_sd':sd.tolist(),'baseline_intercept':base.intercept_.tolist(),'baseline_coefficients':base.coef_[0].tolist(),'family_note':'10000-replicate one-step penalized cluster bootstrap, not exact refit bootstrap; exploratory limitation'}
def describe_later(games,market):
 # Descriptive refit on each later season: never used to predict that season.
 X,y,dates,ids=training(games,market)
 if len(set(y))<2:return None
 _,_,mean,sd,_=models[market];xx=X.copy();xx[:,:6]=(xx[:,:6]-mean)/sd
 m=LogisticRegression(C=1,penalty='l2',solver='lbfgs',max_iter=2000).fit(xx,y);pr=m.predict_proba(xx)[:,1];coef=np.r_[m.intercept_,m.coef_[0]];gd,gp=coefficient_bootstrap(xx,y,pr,ids,coef);dd,dp=coefficient_bootstrap(xx,y,pr,dates,coef);ns=['intercept','strike']+names+(['selected_home'] if market=='spread' else [])
 return {'games':len(games),'rows':len(y),'dates':int(len(set(dates))),'coefficients':{nm:{'coefficient':float(c),'game_ci95':gd[i].tolist(),'date_ci95':dd[i].tolist(),'game_bootstrap_p':gp[i],'date_bootstrap_p':dp[i]} for i,(nm,c) in enumerate(zip(ns,coef))},'note':'Descriptive later-season outcome refit, not used for predictions; 10000-replicate one-step cluster bootstrap, not exact full refits.'}
def predict(g,market,side,line):
 model,base,mean,sd,bidx=models[market];v=np.array([line,*vector(g,market,side)]+([int(side=='home')] if market=='spread' else []),float);v[:6]=(v[:6]-mean)/sd
 return float(model.predict_proba(v[None,:])[0,1]),float(base.predict_proba(v[None,bidx])[0,1])
def boot_metrics(rows,comp):
 if not rows:return None
 v=[]
 for r in rows:
  p=np.clip(r['p'],.001,.999);a=np.clip(r[comp],.001,.999);y=r['y'];v.append([r['date'],r['id'],(p-y)**2-(a-y)**2,-y*np.log(p/a)-(1-y)*np.log((1-p)/(1-a))])
 d=pd.DataFrame(v,columns=['date','id','brier','ll']);out={'n':len(d),'games':d.id.nunique(),'dates':sorted(d.date.unique().tolist()),'brier':float(d.brier.mean()),'ll':float(d.ll.mean())}
 for key in ('id','date'):
  z=d.groupby(key).agg(n=('brier','size'),b=('brier','sum'),l=('ll','sum')).to_numpy();ci=None;pval=None
  if len(z)>1:
   b=z[rng.integers(0,len(z),(10000,len(z)))].sum(1);x=b[:,1:]/b[:,0,None];ci=np.quantile(x,[.025,.975],axis=0).T.tolist();pval=[min(1.,2*min((np.sum(x[:,i]<=0)+1)/10001,(np.sum(x[:,i]>=0)+1)/10001)) for i in (0,1)]
  out[key+'_ci95']=ci;out[key+'_two_sided_p']=pval
 return out
def pregame(games,market):
 rows=[]
 for g in games:
  line=1.5 if market=='spread' else 5.5;p,b=predict(g,market,'home',line);y=int((g['home_score']-g['away_score']>line) if market=='spread' else (g['home_score']+g['away_score']>line));rows.append({'id':g['id'],'date':g['date'],'p':p,'baseline':b,'y':y})
 return {'vs_baseline':boot_metrics(rows,'baseline'),'hit_rate':float(np.mean([r['y'] for r in rows])) if rows else None,'mean_predicted':float(np.mean([r['p'] for r in rows])) if rows else None}
# Map PBP NHL native game IDs to replay ESPN IDs by exact date and home/away abbreviations.
def canon(t):return {'LA':'LAK','NJ':'NJD','SJ':'SJS','TB':'TBL','UTAH':'UTA','WAS':'WSH'}.get(t,t)
E=json.loads((O/'events.json').read_text());lookup={}
for g in test:lookup.setdefault((g['date'],canon(g['home']),canon(g['away'])),[]).append(g)
match={};ambiguous=0
for e in E:
 if e['league']!='nhl':continue
 q=lookup.get((e['date'],canon(e['home_abbr']),canon(e['away_abbr'])),[])
 if len(q)==1:match[str(e['event_id'])]=q[0]
 elif len(q)>1:ambiguous+=1
q=pd.read_parquet(O/'joined.parquet');q=q[(q.sport=='nhl')&(q.horizon==60)&(q.side=='yes')&q.y.isin([0,1])&q.gid.astype(str).isin(match)];q=q.copy();q['dist']=(q.mid-.5).abs();q=q.sort_values(['gid','market','dist','ticker']).drop_duplicates(['gid','market'])
priced={}; predictions=[]
for market in ('spread','total'):
 rows=[]
 for r in q[q.market==market.upper()].itertuples():
  g=match[str(r.gid)];line=-r.line if market=='spread' else r.line;side=r.selection if market=='spread' else 'home'
  if line not in ((1.5,2.5) if market=='spread' else tuple(np.arange(1.5,11.,1.))):continue
  y=int((g['home_score']-g['away_score']>line if side=='home' else g['away_score']-g['home_score']>line) if market=='spread' else (g['home_score']+g['away_score']>line))
  if y!=int(r.y):continue
  p,b=predict(g,market,side,line);rows.append({'id':g['id'],'date':g['date'],'p':p,'baseline':b,'ask':float(r.ask),'y':y,'ticker':r.ticker,'line':line,'side':'yes','selection':side,'tip':r.start_utc,'quote_at':r.fetched_at})
 sel=[r for r in rows if r['p']>=r['ask']+.04];costs=[r['ask']+math.ceil(100*.07*r['ask']*(1-r['ask']))/100 for r in sel]
 priced[market]={'vs_ask':boot_metrics(rows,'ask'),'vs_baseline':boot_metrics(rows,'baseline'),'selection':{'n':len(sel),'hits':sum(r['y'] for r in sel),'roi_after_fees':(sum(r['y']-c for r,c in zip(sel,costs))/sum(costs) if costs else None)},'price_offset_model':'unavailable without 2023–25 timed Kalshi priced training; these are outcome-only probabilities'};predictions.extend([{**r,'market':market} for r in rows])
# Conditional outcome is descriptive; event-state score on the last three minutes is not a pregame input.
conditional={}
for nm,gg in [('training',train),('validation',valid),('final_2026',test)]:
 subset=[g for g in gg if g['leader17'] in (g['home_id'],g['away_id'])];wins=sum((g['home_score']-g['away_score']>=2 if g['leader17']==g['home_id'] else g['away_score']-g['home_score']>=2) for g in subset);entry={'n':len(subset),'wins_by_leader_2plus':wins,'frequency':wins/len(subset) if subset else None}
 if len(subset)>30 and 0<wins<len(subset):
  X=[];Y=[];ids=[];dates=[]
  for g in subset:
   side='home' if g['leader17']==g['home_id'] else 'away';X.append([*vector(g,'spread',side),int(side=='home')]);Y.append(int((g['home_score']-g['away_score']>=2 if side=='home' else g['away_score']-g['home_score']>=2)));ids.append(g['id']);dates.append(g['date'])
  X=np.array(X);Y=np.array(Y);_,_,m0,sd0,_=models['spread'];X[:,:5]=X[:,:5]/sd0[1:6];mod=LogisticRegression(C=1,penalty='l2',solver='lbfgs',max_iter=2000).fit(X,Y);pr=mod.predict_proba(X)[:,1];co=np.r_[mod.intercept_,mod.coef_[0]];gd,gp=coefficient_bootstrap(X,Y,pr,ids,co);dd,dp=coefficient_bootstrap(X,Y,pr,dates,co);ns=['intercept']+names+['leader_home'];entry['coefficients']={k:{'coefficient':float(c),'game_ci95':gd[i].tolist(),'date_ci95':dd[i].tolist(),'game_bootstrap_p':gp[i],'date_bootstrap_p':dp[i]} for i,(k,c) in enumerate(zip(ns,co))};entry['note']='Outcome-defined leader at 17:00; descriptive and never usable as a pregame selection. 10000-replicate one-step cluster bootstrap, not exact refits.'
 conditional[nm]=entry
later={m:{'validation_2025':describe_later(valid,m),'final_2026':describe_later(test,m)} for m in ('spread','total')}
# Holm family uses ten validation-date coefficient p-values plus two final-year price Brier bootstrap p-values.
pvals={}
for market in ('spread','total'):
 for nm in names:
  z=later[market]['validation_2025']['coefficients'][nm];pvals[market+'|'+nm]=z['date_bootstrap_p']
 pvals[market+'|price_brier']=((priced[market]['vs_ask'] or {}).get('date_two_sided_p') or [1,1])[0]
ranked=sorted(pvals,key=pvals.get);adj={};run=0
for i,k in enumerate(ranked):run=max(run,(len(ranked)-i)*pvals[k]);adj[k]=min(1.,run)
out={'coverage':coverage,'status':'historical exposed; no promotion','model':modeldata,'predefined_outcomes':{m:{'validation_2025':pregame(valid,m),'final_2026':pregame(test,m),'descriptive_2025_coefficients':later[m]['validation_2025'],'descriptive_2026_coefficients':later[m]['final_2026']} for m in ('spread','total')},'conditional_leader_at_17min':conditional,'price_comparison_2026':priced,'price_match':{'matched_replay_events':len(match),'ambiguous_events':ambiguous,'selected_yes_sides':len(predictions)},'holm_12':{'raw':pvals,'adjusted':adj,'warning':'Validation coefficient p-values use a 10000-replicate one-step date-cluster bootstrap rather than prespecified full refits; price losses use direct paired cluster bootstrap. Exploratory, not a promotion test.'}}
(O/'nhl_predictions.json').write_text(json.dumps(predictions,indent=2)+'\n');(O/'experiment_results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
