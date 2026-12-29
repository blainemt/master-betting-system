#!/usr/bin/env python3
"""Candidate ML model fitted only on frozen 2023-25 aggregates; 2025-26 OOS."""
import glob,json,sys
from pathlib import Path
from statistics import mean
import numpy as np
from sklearn.linear_model import LogisticRegression
sys.path.insert(0,'/workspace/master-betting/research/live_game')
import clock_model as cm
OUT=Path(__file__).resolve().parent
train=json.loads(Path('/workspace/master-betting/research/live_game/results/clock_emp_v1_train.json').read_text())
# Frozen aggregates retain time bins and four-point margin bins, not individual
# plays. Fit directly to weighted win/loss counts, using each bin midpoint.
mid={'Q1':2520,'Q2':1800,'Q3':1080,'Q4_12_6':540,'Q4_6_3':270,'Q4_3_1':120,'Q4_1_0':30}
def features(sec,margin):
 remaining=sec/2880; m=margin/10
 return [m,remaining,m*remaining]
X=[];Y=[];W=[]
for key,(n,w) in train['win_counts'].items():
 tb,margin=key.split('|')
 if tb not in mid:continue
 for y,weight in [(1,w),(0,n-w)]:
  if weight:X.append(features(mid[tb],int(margin)+1.5));Y.append(y);W.append(weight)
model=LogisticRegression(C=1.0,solver='lbfgs',max_iter=1000)
model.fit(np.array(X),np.array(Y),sample_weight=np.array(W))
(OUT/'clock_emp_v2_candidate.json').write_text(json.dumps({'rule_id':'clock_emp_v2','status':'candidate_not_frozen','market':'home moneyline','training_artifact':'research/live_game/results/clock_emp_v1_train.json','training_n_games':train['n_games'],'training_n_snapshots':train['n_snapshots'],'training_method':'weighted logistic regression on frozen training win_counts for regulation time-bin midpoint and four-point margin-bin midpoint','features':['margin/10','seconds_remaining/2880','(margin/10)*(seconds_remaining/2880)'],'regularization_C':1.0,'intercept':float(model.intercept_[0]),'coefficients':model.coef_[0].tolist(),'foul_possession':'not included: no pre-2025 individual play feature records in frozen training aggregates','evaluation_restriction':'regulation, home ML'},indent=2)+'\n')
rows=[]; skipped={}; games=0
for path in sorted(glob.glob('/workspace/master-betting/data/nba_factors/summary_slim/*.json')):
 d=json.loads(Path(path).read_text()); date=d.get('date','')
 if not ('2025-10-01'<=date<'2026-08-01'):continue
 comps=d.get('competitors',[])
 try:
  h=int(next(t['score'] for t in comps if t['homeAway']=='home'));a=int(next(t['score'] for t in comps if t['homeAway']=='away'))
 except (ValueError,StopIteration,KeyError,TypeError):skipped['no_finals']=skipped.get('no_finals',0)+1;continue
 if h==a:skipped['tied_final']=skipped.get('tied_final',0)+1;continue
 snaps={}
 for play in d.get('plays',[]):
  p=cm.period_number(play.get('p')); clock=cm.clock_to_seconds(play.get('c'))
  if p is None or not 1<=p<=4 or clock is None:continue
  try: hm=int(play['h'])-int(play['a']); total=int(play['h'])+int(play['a'])
  except (KeyError,ValueError,TypeError):continue
  sec,_=cm.sec_remaining_regulation(p,clock)
  if not 0<sec<=2880 or not 0<=clock<=720: continue
  snaps[(p,sec//60)]=(sec,hm,total)
 if not snaps:skipped['no_plays']=skipped.get('no_plays',0)+1;continue
 # Verify play sequence reaches final score (including overtime where present).
 last=d['plays'][-1]
 if (last.get('h'),last.get('a'))!=(h,a):skipped['final_disagreement_or_incomplete']=skipped.get('final_disagreement_or_incomplete',0)+1;continue
 games+=1;y=int(h>a)
 for sec,margin,total in snaps.values():
  v1=cm.predict(train,sec,False,margin,total,'ML','home',None)
  v2=float(model.predict_proba(np.array([features(sec,margin)]))[0,1]);v2=cm.clip_p(v2)
  rows.append((d['id'],sec,y,v1,v2))
def met(rs,ix):
 return {'n_snapshots':len(rs),'n_games':len({r[0] for r in rs}),'logloss':mean(cm.logloss(r[ix],r[2]) for r in rs) if rs else None,'brier':mean(cm.brier(r[ix],r[2]) for r in rs) if rs else None}
result={'games':games,'snapshots':len(rows),'excluded':skipped,'overall':{'v1':met(rows,3),'v2':met(rows,4)},'reliability':{}}
for name,ix in [('v1',3),('v2',4)]:
 result['reliability'][name]={}
 for lo in [0.7,0.8]:
  rs=[r for r in rows if lo<=r[ix]<lo+0.1]
  result['reliability'][name][f'{lo:.1f}-{lo+0.1:.1f}']={'n_snapshots':len(rs),'n_games':len({r[0] for r in rs}),'mean_forecast':mean(r[ix] for r in rs) if rs else None,'observed_home_wins':mean(r[2] for r in rs) if rs else None}
(OUT/'v2_oos_metrics.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
