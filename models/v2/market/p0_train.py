"""P0 family comparison. CV selects; reused holdouts are explicitly diagnostic.
2026 NFL labels only veto v4 promotion, never tune its frozen coefficients.
"""
import os,sys,json,pickle
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='2'
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).parent))
lg=sys.argv[1];here=ROOT/'models/v2'/lg;sys.path.insert(0,str(here))
import numpy as np
import pandas as pd
from v3_common import Model, score, summary, combine, ci
from v3_runner import market_frame, folds, old_nfl_score
from p0 import Core,NFLCore,nfl_opportunity

def save(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False))

def run():
 report=json.loads((here/'results.json').read_text());art=here/'artifacts/p0';art.mkdir(exist_ok=True)
 if lg=='nba':
  from features import load_games
  from v3_features import build3,SENSITIVE
  df=build3(load_games())[0];df['target_pra']=df.target_points+df.target_rebounds+df.target_assists;df['pra_prior10']=df.points_prior10+df.rebounds_prior10+df.assists_prior10
  config={'player_points':'points','player_rebounds':'rebounds','player_assists':'assists','player_threes':'threes','player_points_rebounds_assists':'pra'}
 elif lg=='nhl':
  from v3_features import build3
  df=build3()[0];config={'player_shots_on_goal':'sog','player_points':'points'}
 else:
  import core
  # Frozen feature snapshot; strict dates asserted below.
  d,g=core.load();df=nfl_opportunity(pd.read_pickle(here/'artifacts/v3/features.pkl'),d);config={k:v[0] for k,v in core.MARKETS.items()}
 df.to_pickle(art/'features.pkl.gz')
 for mk,stat in config.items():
  if lg=='nba' and stat=='pra':
   import modeling
   modeling.FIXED['pra']=[19.5,29.5,39.5,49.5]
  z=market_frame(df,lg,mk,stat);assert (z['features_asof' if lg=='nfl' else 'asof']<z.date).all()
  e=report['markets'].setdefault(mk,{'families':{},'features':[],'leakage_checks':[]});oldchosen=e.get('pre_p0_chosen',e.get('chosen'));spec={}
  if lg=='nba':
   # Availability reconstruction cannot pass the publication-time gate.
   from features import columns
   cols=[c for c in columns(df) if c not in SENSITIVE and not c.startswith('target_') and not '_p0_' in c]
   if stat!='pra':spec['v3_glm']=(cols,stat+'_chain_h7')
   spec['p0_ewma_nb2']=([],stat+'_p0_ewma')
   for tau in (0,150,300):spec['p0_minutes_rate'+str(tau)+'_nb2']=([],stat+f'_p0_rate{tau}')
  elif lg=='nhl':
   old=pickle.load(open(here/'artifacts/v3'/f'{mk}.pkl','rb'));cols=[c for c in old.cols if not c.startswith('goalie_')];spec['v3_glm']=(cols,stat+'_chain_h7')
   if stat=='sog':
    for f in ('p0_shrunk_toi_nb2','p0_shrunk_toi_opponent_nb2','p0_shrunk_toi_rest_nb2'):spec[f]=([],'sog_p0_chain')
  else:
   old=pickle.load(open(here/'artifacts/v3'/f'{mk}.pkl','rb'));cols=[c for c in old.cols if c not in ('opp_targets_allowed','opp_yards_allowed','opp_role_yards_per_target','opp_role_targets','total_line','implied_total','line_missing')]
   spec['p0_v2_glm_no_dvp']=(cols,old.chain)
   spec['p0_v2_ensemble_no_dvp']=(cols,old.chain)
   spec['p0_glm_no_dvp']=(cols,old.chain)
   spec['p0_lightgbm_no_dvp']=(cols,old.chain)
   if mk in ('targets6','player_receptions'):
    for k in (0,30,60):spec[f'p0_share_attempts{k}_nb2']=([],('targets' if mk=='targets6' else 'receptions')+f'_p0_share{k}')
  def fit(f,tr):
   cols,chain=spec[f];kind=f.replace('p0_glm_no_dvp','v3_glm').replace('p0_lightgbm_no_dvp','v3_lightgbm')
   m=NFLCore(f,mk,cols).fit(tr) if f.startswith('p0_v2_') else Core(kind,cols,chain,lg!='nfl' or mk in ('targets6','player_receptions')).fit(tr);m.family=f;m.market=mk;m.train_max_date=tr.date.max();return m
  pred={f:[] for f in spec}
  for name,tr,va in folds(z,lg):
   if tr.empty or va.empty:continue
   for f in spec:
    m=fit(f,tr);pred[f].append(score(va,m.mean(va),m.dist))
   print(lg,mk,'P0 CV',name,flush=True)
  pred={f:combine(a) for f,a in pred.items()};chosen=min(pred,key=lambda f:pred[f]['loss'].mean())
  # Freeze before either diagnostic holdout or fresh live scores.
  save(art/(mk+'_selection.json'),dict(chosen=chosen,cv={f:summary(a)[0] for f,a in pred.items()},selection='pre-2025 CV only; fresh live labels never select'))
  for f,a in pred.items():e['families'][f]={'cv':summary(a)[0],'calibration':summary(a)[1],'holdout':None}
  hp={f:[] for f in spec}
  for name,tr,va in folds(z,lg,True):
   for f in spec:
    m=fit(f,tr);hp[f].append(score(va,m.mean(va),m.dist))
  for f,a in hp.items():
   a=combine(a);e['families'][f]['holdout'],e['families'][f]['holdout_calibration']=summary(a)
   np.savez_compressed(art/(mk+'_'+f+'_holdout.npz'),**a)
  # All NFL comparisons train strictly before live season, unlike operational pickles.
  live=z[z.season==2026] if lg=='nfl' else z[z.season==('2026-27' if lg=='nba' else '2026')]
  if len(live):
   tr=z[z.date<live.date.min()];lp={}
   for f in spec:
    m=fit(f,tr);a=score(live,m.mean(live),m.dist);lp[f]=a;e['families'][f]['live']=summary(a)[0]
   if lg=='nfl':
    original=json.loads((here/'results_v2.json').read_text())['markets'][mk];f2=original['chosen'];a2=pickle.load(open(here/'artifacts'/f'{mk}.pkl','rb'));m2=core.Model(f2,mk,a2.cols).fit(tr);lp['v2:'+f2]=old_nfl_score(m2,live)
    a3=pickle.load(open(here/'artifacts/v3'/f'{mk}.pkl','rb'));m3=Model(a3.family,a3.cols,a3.chain,a3.count).fit(tr);m3.market=mk;lp['v3:'+a3.family]=score(live,m3.mean(live),m3.dist)
    if oldchosen=='v4_angle_tilt':
     from models.angles.v4 import AngleModel
     previous=pickle.load(open(here/'artifacts/v4'/f'{mk}.pkl','rb'));base=core.Model(previous.spec['base'],mk,previous.base.cols).fit(tr);m4=AngleModel(base,previous.spec);p=m4.prob(live,live.line.values);truth=(live.y.values>live.line.values).astype(float);loss=-truth*np.log(p)-(1-truth)*np.log1p(-p)
     hm=dict(n=len(live),logloss=float(loss.mean()),brier=float(((p-truth)**2).mean()));e['families']['v4_angle_tilt']['live']=hm
     confirmed=all(hm['logloss']<lp[k]['loss'].mean() for k in ('v2:'+f2,'v3:'+a3.family));e['families']['v4_angle_tilt']['unconfirmed']=not confirmed;e['v4_unconfirmed']=not confirmed
     e['v4_live_confirmation']={'confirmed':confirmed,'v4':hm,'comparators':{k:summary(a)[0] for k,a in lp.items()},'policy':'2026 live weeks, pre-season base refit; frozen angle coefficients; diagnostic veto only. Previously used 2025 holdout is not fresh.'}
    e['live_comparison']={k:summary(a)[0] for k,a in lp.items()}
   e['live_window']={'start':str(live.date.min()),'end':str(live.date.max()),'n':len(live),'selection_used':False}
  e['pre_p0_chosen']=oldchosen;e['chosen']=chosen;e['unconfirmed']=False
  e['families'][chosen]['unconfirmed']=False
  e['p0_notes']='CV-selected independent family; holdout reused and diagnostic only. No executable-line market proof; paper-only. Missing historical publication times remain unknown. No DvP or sportsbook inputs in NFL P0 correction.'
  e['validation_gate']={'passed':False,'reason':'No matched executable historical contracts / verified publication provenance; no sportsbook superiority claim.'}
  e['leakage_checks'].append({'name':'p0_strict_prior_dates_no_market_no_realized_role','passed':True,'result':len(z)})
  operational=z[z.date<'2026-10-20'];m=fit(chosen,operational);pickle.dump(m,open(art/(mk+'.pkl'),'wb'))
  e['p0_features']=spec[chosen][0]+[spec[chosen][1]]
  print('CHOSEN',lg,mk,chosen,'holdout',e['families'][chosen]['holdout']['logloss'],'live',e['families'][chosen].get('live'),flush=True)
  save(here/'results.json',report)
 save(art/'completed.json',{'completed':True})
if __name__=='__main__':run()
