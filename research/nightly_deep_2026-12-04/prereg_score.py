#!/usr/bin/env python3
"""Score retrospective *input* sensitivities; never confuse them with issued candidates."""
import json,sys,collections
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit,logit
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
results=json.loads((O/'snapshot_results.json').read_text())['results'];tracker={}
for line in (R/'research/forward_tracker/log.jsonl').open():
 x=json.loads(line)
 try:
  t=pd.Timestamp(x['logged_at']);s=pd.Timestamp(x['tip']);k=(x['ticker'],x['side'])
  if x['tip'][:10]!='2026-12-03' or t>=s or x['side']!='yes':continue
  if k not in tracker or t<pd.Timestamp(tracker[k]['logged_at']):tracker[k]=x
 except (KeyError,ValueError,TypeError):pass
rng=np.random.default_rng(20261204)
def metrics(rows,comp):
 if not rows:return None
 z=[]
 for g in sorted({r['game'] for r in rows}):
  a=[r for r in rows if r['game']==g];y=np.array([r['y'] for r in a]);p=np.clip([r['q'] for r in a],.001,.999);c=np.clip([r[comp] for r in a],.001,.999);z.append([len(a),sum((p-y)**2-(c-y)**2),sum(-y*np.log(p/c)-(1-y)*np.log((1-p)/(1-c)))])
 z=np.array(z);v=z.sum(0);ci=None
 if len(z)>1:
  b=z[rng.integers(0,len(z),(10000,len(z)))].sum(1);ci=np.quantile(b[:,1:]/b[:,0,None],[.025,.975],axis=0).T.tolist()
 return {'sides':int(v[0]),'games':len(z),'dates':['2026-12-03'],'brier':float(v[1]/v[0]),'log_loss':float(v[2]/v[0]),'game_ci95':ci,'date_ci95':None}
fits={}
for day in ('2026-11-29','2026-11-30','2026-12-01','2026-12-02','2026-12-03'):
 for suf in (('','_v2') if day in ('2026-11-29','2026-11-30') else ('',)):
  fits[day+suf]=json.loads((R/f'research/nightly_deep_{day}/frozen_refits{suf}.json').read_text())['fits']
g=pd.read_parquet(O/'joined.parquet');g=g[(g.date=='2026-12-03')&(g.horizon==60)&g.y.isin([0,1])];out={}
for label,fs in fits.items():
 entry={'primary_issued_candidate_located':0,'multiplicity':{'within_set_tests':8 if label=='2026-12-03' else 24 if label in ('2026-12-01','2026-12-02') else 12,'set_multiplier':{'2026-11-29':1,'2026-11-29_v2':2,'2026-11-30':3,'2026-11-30_v2':4,'2026-12-01':5,'2026-12-02':6,'2026-12-03':7}[label], 'missing_tests_p':1},'required':{'games':100,'dates':30},'game_line_reconstructed_dec03':{},'selected_tracker_cbb_dec03':{},'note':'Inputs paired retrospectively. No independently issued candidate found; not the qualifying forecast, and selected or reconstructed sources are ineligible for primary promotion.'}
 for cell,fit in fs.items():
  sport,market=cell.split('|')
  if sport in ('nba','nhl') and market in ('SPREAD','TOTAL'):
   d=g[(g.sport==sport)&(g.market==market)];rows=[]
   for r in d.itertuples():
    cap=r.ask if r.p>=.95 or (label=='2026-12-03' and r.p<=.05) else r.p;q=r.ask+fit['w']*(cap-r.ask);rows.append({'game':str(r.gid),'y':r.y,'q':q,'ask':r.ask,'production':r.ask})
   entry['game_line_reconstructed_dec03'][cell]={'vs_ask':metrics(rows,'ask'),'vs_production':metrics(rows,'production')}
  if sport=='cbb':
   rows=[]
   for r in tracker.values():
    if r.get('sport')!='ncaab' or r.get('market')!= {'winner':'moneyline'}.get(market,market):continue
    native=results.get(r['ticker'],{});res=native.get('result');a=r.get('ask');p=r.get('model_p')
    if native.get('status') not in ('settled','finalized') or res not in ('yes','no') or not isinstance(a,(float,int)) or not 0<a<1 or not isinstance(p,(float,int)):continue
    q=a+fit['w']*((a if p>=.95 else p)-a);rows.append({'game':str(r['game_id']),'y':int(res=='yes'),'q':q,'ask':a,'production':a})
   entry['selected_tracker_cbb_dec03'][cell]={'vs_ask':metrics(rows,'ask')}
 out[label]=entry
prior=json.loads((R/'research/nightly_deep_2026-12-03/cbb_prereg_results.json').read_text())
report={'sets':out,'prior_cbb_shadow_dec1_dec2_eligible_inputs_not_issued_candidate':{k:{'segments':v['segments'],'operational_candidate_issued_primary':v['operational_candidate_issued_primary']} for k,v in prior['sets'].items()},'nov29_paper_reference':'research/nightly_deep_2026-11-30/score_results.json','forward_experiments':{'nov29_road_trip':'No independently issued post-freeze feature and prediction located in checked nightly/forward archives.','nov30_goalie_rebound':'No independently issued post-freeze feature and prediction located in checked nightly/forward archives.','dec01_cbb_crew':'No independently issued post-freeze feature and prediction located in checked nightly/forward archives.','dec02_cbb_tempo':'No independently issued post-freeze feature and prediction located in checked nightly/forward archives.','dec03_cbb_sigma':'No independently issued sigma candidate with required prior-game/forecast/size custody located in checked nightly/forward archives.'},'qualification':'0 is located qualifying issued candidates in checked sources, not a repository-wide proof of absence. No date significance from a one-date sensitivity. No sealed or closed cohort used.'}
(O/'prereg_results.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps(report,indent=2))
