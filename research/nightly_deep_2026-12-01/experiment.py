"""Post-registration exposed retrospective CBB crew diagnostic; no live writes."""
import json,hashlib,collections,math
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import logit
from sklearn.linear_model import LogisticRegression
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;H=R/'research/college_pregame_2026-11-28'
games=pd.read_parquet(H/'cbb_games.parquet');games=games[(games.season==2027)&games.final].copy();games['game_id']=games.game_id.astype(str);games['date']=pd.to_datetime(games.start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');games=games[games.date<='2026-11-30']; gm=games.set_index('game_id').to_dict('index')
records=[];cnt=collections.Counter(); summary_hash=hashlib.sha256()
for f in sorted((H/'summaries').glob('*.json')):
 gid=f.stem
 if gid not in gm:continue
 try:
  raw=f.read_bytes();summary_hash.update(f.name.encode()+b'\0'+hashlib.sha256(raw).digest());d=json.loads(raw);offs=[v['fullName'].strip() for v in d['gameInfo']['officials']];teams=d['boxscore']['teams'];fouls=[int(next(v['displayValue'] for v in t['statistics'] if v['name']=='fouls')) for t in teams]
  if len(offs)!=3 or len(set(offs))!=3 or len(fouls)!=2:raise ValueError('bad crew or box')
  records.append(dict(gid=gid,date=gm[gid]['date'],officials=offs,fouls=sum(fouls)))
 except (ValueError,KeyError,StopIteration,TypeError):cnt['bad_summary']+=1
records.sort(key=lambda r:(r['date'],r['gid']));past=collections.defaultdict(list);tot=[];features={}
for date in sorted({r['date'] for r in records}):
 day=[r for r in records if r['date']==date]
 for r in day:
  if all(len(past[n])>=3 for n in r['officials']) and tot:features[r['gid']]=(np.mean([np.mean(past[n]) for n in r['officials']])-np.mean(tot))/10
 for r in day:
  tot.append(r['fouls'])
  for n in r['officials']:past[n].append(r['fouls'])
x=pd.read_parquet(H/'replay_2026_rows.parquet');x=x[(x.sport=='cbb')&(x.family=='total')&(x.phase=='replay_2026')&(x.y.isin([0,1]))&(x.bid>0)&(x.ask<1)&(x.bid<=x.ask)].copy();x['game_id']=x.game_id.astype(str);x['distance']=(x.mid-.5).abs();x=x.sort_values(['game_id','distance','ticker']).drop_duplicates('game_id');x=x[x.game_id.isin(features)].copy();x['foul_feature']=x.game_id.map(features);x['date']=pd.to_datetime(x.start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');x=x.sort_values(['date','game_id']);dates=sorted(x.date.unique());out={'available_summary_games':len(records),'crew_feature_priced_games':len(x),'priced_dates':dates,'errors':dict(cnt),'forward_eligible':0,'summary_manifest_sha256':summary_hash.hexdigest(),'source_sha256':{str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [H/'cbb_games.parquet',H/'replay_2026_rows.parquet']}}
if len(dates)<2:out['status']='insufficient_dates'
else:
 x['logit_ask']=logit(x.ask.clip(.001,.999)); predictions=[];coefs=[]
 for day in dates[len(dates)//2:]:
  tr=x[x.date<day];te=x[x.date==day]
  if len(tr)<100 or tr.y.nunique()<2:continue
  base=LogisticRegression(C=1,max_iter=1000).fit(tr[['logit_ask']],tr.y);cand=LogisticRegression(C=1,max_iter=1000).fit(tr[['logit_ask','foul_feature']],tr.y)
  t=te.copy();t['base']=base.predict_proba(te[['logit_ask']])[:,1];t['candidate']=cand.predict_proba(te[['logit_ask','foul_feature']])[:,1];predictions.append(t);coefs.append({'date':day,'n_train':len(tr),'coefficient':float(cand.coef_[0][1])})
 if not predictions:out['status']='insufficient_training'
 else:
  t=pd.concat(predictions,ignore_index=True);train=x[x.date<t.date.min()];model=LogisticRegression(C=1,max_iter=1000).fit(train[['logit_ask','foul_feature']],train.y);ins=model.predict_proba(train[['logit_ask','foul_feature']])[:,1];rng=np.random.default_rng(20261201);bcoef=[]
  for _ in range(500):
   ix=rng.integers(0,len(train),len(train));z=train.iloc[ix]
   if z.y.nunique()<2:continue
   bcoef.append(float(LogisticRegression(C=1,max_iter=1000).fit(z[['logit_ask','foul_feature']],z.y).coef_[0][1]))
  out_model=LogisticRegression(C=1,max_iter=1000).fit(t[['logit_ask','foul_feature']],t.y);out_coeff=[]
  for _ in range(500):
   z=t.iloc[rng.integers(0,len(t),len(t))]
   if z.y.nunique()==2:out_coeff.append(float(LogisticRegression(C=1,max_iter=1000).fit(z[['logit_ask','foul_feature']],z.y).coef_[0][1]))
  out['outcome_diagnostic_later_sample']={'n':len(t),'coefficient_per_10_fouls':float(out_model.coef_[0][1]),'game_bootstrap_ci95':np.quantile(out_coeff,[.025,.975]).tolist() if out_coeff else None,'note':'Descriptive fit on the later outcomes, not the prospective coefficient or a promotion test.'}
  out['in_sample']={'n':len(train),'dates':int(train.date.nunique()),'coefficient_per_10_fouls':float(model.coef_[0][1]),'game_bootstrap_ci95':np.quantile(bcoef,[.025,.975]).tolist() if bcoef else None,'brier':float(np.mean((ins-train.y)**2)),'ll':float(np.mean(-train.y*np.log(np.clip(ins,.001,.999))-(1-train.y)*np.log1p(-np.clip(ins,.001,.999))))}
  y=t.y.to_numpy();cand=t.candidate.to_numpy();cmp={'baseline':t.base.to_numpy(),'ask':t.ask.to_numpy()};tests={}
  for name,q in cmp.items():
   for metric in ('brier','ll'):
    if metric=='brier':delta=(cand-y)**2-(q-y)**2
    else:
     a=np.clip(cand,.001,.999);b=np.clip(q,.001,.999);delta=-y*np.log(a/b)-(1-y)*np.log((1-a)/(1-b))
    result={'mean':float(delta.mean())}
    for cl in ('game_id','date'):
     d=pd.DataFrame({'c':t[cl].to_numpy(),'d':delta});agg=d.groupby('c').d.agg(['sum','count']).to_numpy();z=agg[rng.integers(0,len(agg),(10000,len(agg)))].sum(1);v=z[:,0]/z[:,1];result[cl+'_ci95']=np.quantile(v,[.025,.975]).tolist();result[cl+'_two_sided_p']=min(1.,2*min(float(np.mean(v<=0)),float(np.mean(v>=0))))
    tests[name+'_'+metric]=result
  order=sorted(tests,key=lambda k:tests[k]['date_two_sided_p']);running=0
  for rank,k in enumerate(order):running=max(running,(4-rank)*tests[k]['date_two_sided_p']);tests[k]['holm_p']=min(1.,running)
  sel=t[t.candidate>=t.ask+.04].copy();fee=np.ceil(100*.07*sel.ask*(1-sel.ask)-1e-12)/100;cost=sel.ask+fee
  out.update(status='complete_exposed',out_of_sample={'games':len(t),'dates':int(t.date.nunique()),'first':str(t.date.min()),'last':str(t.date.max()),'tests':tests,'coefficients':coefs,'selected':len(sel),'selected_hits':int(sel.y.sum()),'mean_cost':float(cost.mean()) if len(sel) else None,'roi_after_fee':float((sel.y-cost).sum()/cost.sum()) if len(sel) else None},warning='Crew assignments retrospective, potential conditioning on postgame report; neither feature custody nor forecasts are proven prequote. Prices are hourly closes; size not known. No promotion.')
  t.to_csv(O/'experiment_predictions.csv',index=False)
(O/'experiment_results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
