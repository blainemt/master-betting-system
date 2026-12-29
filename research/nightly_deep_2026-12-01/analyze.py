#!/usr/bin/env python3
"""Read-only exposed health audit and prospective candidate fits. Never writes source data."""
import sys,os,json,gzip,hashlib,math,collections
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np,pandas as pd
from scipy.optimize import minimize
from scipy.special import expit,logit
R=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(R))
from engine.alt_ladder import cal_prob,family
P=json.loads((R/'data/engine/alt_ladder_v1.json').read_text()); rng=np.random.default_rng(20261129)
inputs={}
def stamp(p):
 p=Path(p);inputs[str(p.relative_to(R))]=hashlib.sha256(p.read_bytes()).hexdigest()
def metrics(df,cluster='game',draws=3000):
 if df.empty:return None
 y=df.y.to_numpy(float);a=df.ask.to_numpy(float);p=df.prob.to_numpy(float)
 def ll(v):
  v=np.clip(v,.001,.999);return -(y*np.log(v)+(1-y)*np.log1p(-v))
 d=pd.DataFrame({'cl':df[cluster].astype(str).to_numpy(),'b':(p-y)**2-(a-y)**2,'l':ll(p)-ll(a)})
 g=d.groupby('cl',sort=True).agg({'b':'sum','l':'sum'});n=d.groupby('cl').size().to_numpy();k=len(g);s=g.to_numpy();tot=s.sum(axis=0)/len(df)
 ci=None
 if k>1:
  z=rng.integers(0,k,(draws,k)); bs=s[z].sum(axis=1)/n[z].sum(axis=1)[:,None]; ci=np.quantile(bs,[.025,.975],axis=0).T.tolist()
 return {'n':len(df),'games':int(df.game.nunique()),'dates':sorted(df.date.unique().tolist()),'brier':float(tot[0]),'ll':float(tot[1]),'ci_cluster':cluster,'ci95':ci}
def health(d):
 if d.empty:return None
 dates=sorted(d.date.unique());last=dates[-7:];prior=dates[-14:-7];o={'latest':metrics(d[d.date.isin(last)],'date'),'prior':metrics(d[d.date.isin(prior)],'date')}
 # Independent date resamples of each nonoverlapping window, comparing model-minus-market scores.
 if len(last)>1 and len(prior)>1:
  def summed(frame):
   y=frame.y.to_numpy(float);a=np.clip(frame.ask.to_numpy(float),.001,.999);p=np.clip(frame.prob.to_numpy(float),.001,.999)
   df=pd.DataFrame({'date':frame.date.to_numpy(),'n':1,'b':(p-y)**2-(a-y)**2,'l':-y*np.log(p/a)-(1-y)*np.log((1-p)/(1-a))});return df.groupby('date').sum().to_numpy()
  x=summed(d[d.date.isin(last)]);z=summed(d[d.date.isin(prior)]);i=rng.integers(0,len(x),(3000,len(x)));j=rng.integers(0,len(z),(3000,len(z)));xx=x[i].sum(axis=1);zz=z[j].sum(axis=1);delta=xx[:,1:]/xx[:,0,None]-zz[:,1:]/zz[:,0,None];diff=x.sum(axis=0)[1:]/x[:,0].sum()-z.sum(axis=0)[1:]/z[:,0].sum();o['latest_minus_prior_relative_score']={'brier':float(diff[0]),'ll':float(diff[1]),'ci95':np.quantile(delta,[.025,.975],axis=0).T.tolist()}
 return o
# Ticket data: exact ticker/side, first record only, NHL refreshed overwrites matching records.
p=R/'research/strategy_lab/real_legs_graded.json';stamp(p);raw=json.loads(p.read_text());real={}
for r in raw:
 t=r.get('ticker','');side=r.get('side');s=r.get('sport');mp=r.get('p');a=r.get('ask');y=r.get('hit')
 if '-26NOV28' not in t or s not in ('nba','nhl','nfl') or side not in ('yes','no') or not isinstance(mp,(int,float)) or not isinstance(a,(int,float)) or not 0<=mp<=1 or not 0<a<1 or y not in (0,1):continue
 prefix=t.split('-')[0]; is_game=any(prefix.endswith(x) for x in ('GAME','SPREAD','TOTAL','TEAMTOTAL','1H')); market=('GAME:'+prefix if is_game else 'PROP:'+prefix);key=(t,side)
 real.setdefault(key,dict(date='2026-11-28',sport=s,market=market,ticker=t,game=t.split('-')[1],p=float(mp),ask=float(a),y=int(y),source=r.get('file')))
p=R/'research/model_continuous/round_18/results_refreshed.json';stamp(p)
for r in json.loads(p.read_text())['rows']:
 if '-26NOV28' not in r['ticker']:continue
 t=r['ticker'];real[(t,r['side'])]=dict(date='2026-11-28',sport='nhl',market='PROP:player_points',ticker=t,game=t.split('-')[1],p=r['p'],ask=r['ask'],y=r['hit'],source=r['file'])
for r in real.values():r['prob']=cal_prob(r['p'],r['ask'],r['sport'],r['market'],P)
real=pd.DataFrame(real.values()); grading={}
if not real.empty:
 for (s,m),d in real.groupby(['sport','market']):grading[s+'|'+m]=metrics(d,'game')
# paper legs preserve existing ticker-selected-side rule
paper=[]
for day in sorted((R/'data/paper_trial_2026-11-06_to_2026-12-05/days').glob('2026-*')):
 if day.name>='2026-11-28':continue
 fs=sorted(day.glob('leg_grades_*.json.gz'))
 if not fs:continue
 f=fs[-1];stamp(f);best={}
 for r in json.load(gzip.open(f,'rt')):
  p,a=r.get('model_p'),r.get('ask');t=r.get('ticker','')
  if r.get('grade') not in ('win','loss') or not isinstance(p,(float,int)) or not isinstance(a,(float,int)) or not 0<=p<=1 or not 0<a<1 or not t:continue
  v=dict(date=day.name,sport=r['league'],market=r.get('market',''),game=t.split('-')[1],ticker=t,p=float(p),ask=float(a),y=int(r['grade']=='win'))
  if t not in best or p>best[t]['p']:best[t]=v
 paper.extend(best.values())
# Independently refreshed Nov 28 binary settlements from the frozen candidate set.
p=R/'research/nightly_deep_2026-11-29/paper_nov28_grades.json.gz';stamp(p);best={}
for r in json.load(gzip.open(p,'rt'))['graded']:
 p0,a=r['model_p'],r['ask'];t=r['ticker'];v=dict(date='2026-11-28',sport=r['league'],market=r['market'],game=str(r['game']),ticker=t,p=float(p0),ask=float(a),y=int(r['grade']=='win'))
 if t not in best or p0>best[t]['p']:best[t]=v
paper.extend(best.values())
p=R/'research/nightly_deep_2026-11-30/paper_nov29_grades.json.gz';stamp(p);best={}
for r in json.load(gzip.open(p,'rt'))['graded']:
 p0,a=r['model_p'],r['ask'];t=r['ticker'];v=dict(date='2026-11-29',sport=r['league'],market=r['market'],game=str(r['game']),ticker=t,p=float(p0),ask=float(a),y=int(r['grade']=='win'))
 if t not in best or p0>best[t]['p']:best[t]=v
paper.extend(best.values())
paper=pd.DataFrame(paper);paper['prob']=[cal_prob(r.p,r.ask,r.sport,r.market,P) for r in paper.itertuples()];paper=paper.dropna(subset=['prob']); healths={}
for (s,m),d in paper.groupby(['sport',paper.market.map(lambda m:'prop' if str(m).startswith('PROP') else 'game')]):healths['paper|'+s+'|'+m]=health(d)
# Retrospective model replay with actual recorded asks.
p=OUT/'joined.parquet';stamp(p);g=pd.read_parquet(p);g=g[(g.horizon==60)&g.y.isin([0,1])&(g.date<='2026-11-30')].copy();g['game']=g.sport+'|'+g.gid.astype(str);g['prob']=g.p
for (s,m),d in g.groupby(['sport','market']):healths['reconstructed|'+s+'|'+m]=health(d)
# Frozen 2026 college replay; forecasts were retrospective, not original as-issued custody.
p=R/'research/college_pregame_2026-11-28/replay_2026_rows.parquet';stamp(p);c=pd.read_parquet(p);c=c[c.phase=='replay_2026'].copy();c['date']=pd.to_datetime(c.start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');c=c[c.date<='2026-11-30'];c['game']=c.sport+'|'+c.game_id.astype(str);c['prob']=c.model
for (s,m),d in c.groupby(['sport','family']):healths['college_replay|'+s+'|'+m]=health(d)
# Refits are fixed diagnostics trained through cutoff. No same-data promotion.
fits={}
for (s,m),d in g.groupby(['sport','market']):
 p0=np.where(d.p.to_numpy()>=.95,d.ask,d.p);a=d.ask.to_numpy();y=d.y.to_numpy();weights=np.linspace(0,1,101);loss=[]
 for w in weights:
  q=np.clip(a+w*(p0-a),.001,.999);loss.append(float(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))))
 fits[s+'|'+m]={'form':'q=ask+w*(capped_model-ask); model>=.95 -> ask','w':float(weights[np.argmin(loss)]),'n':len(d),'games':int(d.game.nunique()),'dates':sorted(d.date.unique().tolist()),'in_sample_log_loss':min(loss),'source':'reconstructed game probabilities; actual ask'}
for s,mask in [('nba',(paper.sport=='nba')&(paper.p>=.95)),('nfl',(paper.sport=='nfl')&(paper.p>=.8)&(paper.p<.9))]:
 d=paper[mask & paper.market.str.startswith('PROP')];a=np.clip(d.ask.to_numpy(),.001,.999);y=d.y.to_numpy();x=logit(a)
 def obj(z):
  q=np.clip(expit(z[0]+z[1]*x),1e-9,1-1e-9);return float(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))+.0005*((z[0])**2+(z[1]-1)**2))
 if len(d) and len(set(y))==2:
  sol=minimize(obj,[0,1],method='BFGS');fits[s+'|high_prop']={'form':'q=sigmoid(intercept+slope*logit(ask))','intercept':float(sol.x[0]),'slope':float(sol.x[1]),'n':len(d),'games':int(d.game.nunique()),'dates':sorted(d.date.unique().tolist()),'optimizer_success':bool(sol.success),'source':'paper ticker-selected props'}
out={'inputs_sha256':inputs,'grading':grading,'health':healths,'fits':fits,'paper_latest_grade_date':str(paper.date.max()),'real_ticket_rows':len(real),'notes':'All outcomes exposed; game/college forecasts retrospectively reconstructed. CI intervals are paired percentile cluster bootstrap; ask is not necessarily fill. Filtered to game dates through Nov 30 PT; source extracts may end earlier.'}
(OUT/'analysis_results.json').write_text(json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+'\n');print(json.dumps({'grading':grading,'health':healths,'fits':fits,'paper_latest_grade_date':out['paper_latest_grade_date']},indent=2))
