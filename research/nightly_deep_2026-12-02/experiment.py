"""Post-registration CBB tempo mismatch historical diagnostic; no live writes."""
import json,hashlib,math
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import logit
from sklearn.linear_model import LogisticRegression
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
p=R/'research/college_pregame_2026-11-28/replay_2026_rows.parquet'; g=pd.read_parquet(O/'cbb_game_snapshot.parquet');g['game_id']=g.game_id.astype(str);g['date']=pd.to_datetime(g.start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');g=g[(g.date<='2026-12-01')&g.final&g.box_valid&g.tempo.notna()].copy()
x=pd.read_parquet(p);x=x[(x.sport=='cbb')&(x.family=='total')&(x.phase=='replay_2026')&x.y.isin([0,1])&(x.bid>0)&(x.ask<1)&(x.bid<=x.ask)].copy();x['game_id']=x.game_id.astype(str);x['date']=pd.to_datetime(x.start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');x=x[x.date<='2026-12-01'];x['distance']=(x.mid-.5).abs();x=x.sort_values(['game_id','distance','ticker']).drop_duplicates('game_id');x=x.merge(g[['game_id','home_id','away_id']],on='game_id',how='inner',validate='one_to_one');features=[]
for day in sorted(x.date.unique()):
 old=g[g.date<day]; h=old[['home_id','away_id','tempo']].rename(columns={'home_id':'team','away_id':'opp'});a=old[['away_id','home_id','tempo']].rename(columns={'away_id':'team','home_id':'opp'});z=pd.concat([h,a]);avg=z.groupby('team').tempo.agg(['mean','count']);eligible=avg[avg['count']>=5]['mean'];z=z.assign(oppmean=z.opp.map(eligible)).dropna(subset=['oppmean']);opp=z.groupby('team').oppmean.agg(['mean','count']);adj=(eligible-opp['mean']+old.tempo.mean()).where(opp['count']>=5).dropna()
 for r in x[x.date==day].itertuples():
  if r.home_id in adj and r.away_id in adj:
   h0=float(adj[r.home_id]);a0=float(adj[r.away_id]);features.append({'game_id':r.game_id,'home_adj':h0,'away_adj':a0,'home_main':(h0-70)/10,'away_main':(a0-70)/10,'mismatch':abs(h0-a0)/10,'product':(h0-70)*(a0-70)/100})
x=x.merge(pd.DataFrame(features),on='game_id',validate='one_to_one');x=x.sort_values(['date','game_id']);x['logit_ask']=logit(x.ask.clip(.001,.999));dates=sorted(x.date.unique());basecols=['logit_ask','home_main','away_main'];cols=basecols+['mismatch','product'];out={'eligible_games':len(x),'eligible_dates':dates,'source_sha256':{str(q.relative_to(R)):hashlib.sha256(q.read_bytes()).hexdigest() for q in [p,O/'cbb_game_snapshot.parquet']},'first_commit':'931840fec'}
preds=[];coefs=[]
for day in dates[len(dates)//2:]:
 tr=x[x.date<day];te=x[x.date==day]
 if len(tr)<100 or tr.y.nunique()<2:continue
 b=LogisticRegression(C=1,max_iter=1000).fit(tr[basecols],tr.y);c=LogisticRegression(C=1,max_iter=1000).fit(tr[cols],tr.y);t=te.copy();t['base']=b.predict_proba(te[basecols])[:,1];t['candidate']=c.predict_proba(te[cols])[:,1];preds.append(t);coefs.append({'date':day,'n_train':len(tr),'mismatch':float(c.coef_[0][-2]),'product':float(c.coef_[0][-1])})
if not preds:out.update(status='insufficient_training')
else:
 t=pd.concat(preds,ignore_index=True);train=x[x.date<t.date.min()];rng=np.random.default_rng(20261202)
 def coeff(d):
  X=d[cols].to_numpy();y=d.y.to_numpy();m=LogisticRegression(C=1,max_iter=1000).fit(X,y);bs=[]
  for i in range(10000):
   ix=rng.integers(0,len(y),len(y));
   if len(np.unique(y[ix]))<2:continue
   bs.append(LogisticRegression(C=1,max_iter=1000).fit(X[ix],y[ix]).coef_[0][-2:])
  return {'n':len(y),'dates':int(d.date.nunique()),'mismatch':float(m.coef_[0][-2]),'product':float(m.coef_[0][-1]),'game_ci95':np.quantile(bs,[.025,.975],axis=0).T.tolist(),'bootstrap_valid':len(bs)}
 out['initial_training']=coeff(train);out['later_outcome_descriptive']=coeff(t)
 y=t.y.to_numpy();cand=t.candidate.to_numpy();tests={}
 for name,q in [('baseline',t.base.to_numpy()),('ask',t.ask.to_numpy())]:
  for metric in ('brier','ll'):
   a=np.clip(cand,.001,.999);b=np.clip(q,.001,.999);delta=(cand-y)**2-(q-y)**2 if metric=='brier' else -y*np.log(a/b)-(1-y)*np.log((1-a)/(1-b));res={'mean':float(delta.mean())}
   for cl in ('game_id','date'):
    agg=pd.DataFrame({'c':t[cl].to_numpy(),'d':delta}).groupby('c').d.agg(['sum','count']).to_numpy();z=agg[rng.integers(0,len(agg),(10000,len(agg)))].sum(1);v=z[:,0]/z[:,1];res[cl+'_ci95']=np.quantile(v,[.025,.975]).tolist();res[cl+'_two_sided_p']=min(1.,2*min(float(np.mean(v<=0)),float(np.mean(v>=0))))
   tests[name+'_'+metric]=res
 run=0
 for rank,k in enumerate(sorted(tests,key=lambda k:tests[k]['date_two_sided_p'])):run=max(run,(4-rank)*tests[k]['date_two_sided_p']);tests[k]['holm_p']=min(1.,run)
 sel=t[t.candidate>=t.ask+.04];fee=np.ceil(100*.07*sel.ask*(1-sel.ask)-1e-12)/100;cost=sel.ask+fee
 out.update(status='complete_exposed',chronological={'games':len(t),'dates':int(t.date.nunique()),'first':str(t.date.min()),'last':str(t.date.max()),'tests':tests,'coefficients':coefs,'selected':len(sel),'hits':int(sel.y.sum()),'mean_cost':float(cost.mean()) if len(sel) else None,'roi_after_fee':float((sel.y-cost).sum()/cost.sum()) if len(sel) else None},warning='Retrospective input and market replay: prequote feature custody and size unproved; not a forward promotion sample.')
 t.to_csv(O/'experiment_predictions.csv',index=False)
(O/'experiment_results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
