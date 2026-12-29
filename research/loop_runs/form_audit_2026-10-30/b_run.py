"""Wave B offline walk-forward experiment; writes only B_* outputs in this directory."""
import sys,json,pickle,hashlib,math
from pathlib import Path
from collections import defaultdict,Counter
from datetime import timedelta
import numpy as np
from scipy.special import logit,expit
from scipy.stats import nbinom
from b_features import *
from scripts import fit_cal_blend as fc
from scripts.model_reliability import model_source
OUT=Path(__file__).resolve().parent
VAR=list(GROUPS)+['combined'];SHAPES=np.array([SHAPE_BY_STAT[s] for s in ST])

def contracts(games):
 """Primary first served leg; secondary forecast/list cohorts never pooled as independent bets."""
 out=[];cal=[];excluded=Counter();seen=set();inventory={}
 with readonly('master.db') as c:
  inventory['max_pick_id']=c.execute('select max(id) from pick_log').fetchone()[0]
  events={str(r['event_id']):dict(event=str(r['event_id']),home=r['home'],away=r['away'],start=r['start_utc']) for r in c.execute("select * from events where league='nba'")}
  games.update(events)
  for rr in c.execute("select p.*,e.start_utc est from pick_log p join events e using(event_id) where p.result in ('win','loss') and p.model_prob is not null and p.shown_at<e.start_utc and p.selection in ('over','under') and ifnull(p.flags,'') not like '%placed_in_game%' order by p.shown_at,p.id"):
   r=dict(rr)
   if not model_source(r):excluded['non_model']+=1;continue
   key=(str(r['event_id']),norm_name(r['player'] or ''),r['market'],r['selection'],r['line'])
   if key in seen:continue
   seen.add(key);m=r['market_nv'] if r['market_nv'] is not None else r['fair_prob'];m=m if m is not None and 0<m<1 else None
   rec=dict(id=r['id'],event=str(r['event_id']),player=r['player'],side=r['selection'],league=r['league'],p=r['model_prob'],m=m,y=int(r['result']=='win'),slate=day(r['est']),cut=min(day(r['est']),day(r['shown_at'])),first=r['shown_at'],graded_at=r['graded_at'],market=r['market'].removeprefix('PROP:'),line=r['line'],saved_cal=r['cal_p'],source='pick_log',model_version=r['model_version'])
   cal.append(rec)
   if r['league']!='nba':continue
   if rec['market'] not in MARKETS:excluded['unsupported_'+rec['market']]+=1;continue
   if rec['line'] is None:excluded['missing_line']+=1;continue
   out.append(rec)
  inventory['unique_calibration_contracts']=len(cal)
  inventory['primary_supported_contracts']=len(out)
  for r in c.execute("select * from forecasts where league='nba' and status='graded' and y is not null and locked_at<start_utc order by locked_at,id"):
   if r['market'] not in MARKETS:continue
   # Keep v1/v2 in distinct panels; same leg is not an additional primary observation.
   out.append(dict(id=r['id'],event=str(r['event_id']),player=r['player'],side='over',league='nba',p=r['prob'],m=r['nv_prob'],y=int(r['y']),slate=day(r['start_utc']),cut=min(day(r['locked_at']),day(r['start_utc'])),first=r['locked_at'],graded_at=r['graded_at'],market=r['market'],line=r['line'],saved_cal=None,source='forecast_v2' if r['model'].endswith('_v2') else 'forecast_v1',model_version=r['model']))
  grades=defaultdict(dict)
  for r in c.execute("select * from list_grades where result in ('win','loss')"):grades[r['snapshot_id']][r['idx']]=(r['result'],r['graded_at'])
  listseen=set()
  for snap in c.execute('select * from list_snapshots order by created_at,id'):
   for i,r in enumerate(json.loads(snap['rows_json'])):
    if i not in grades[snap['id']] or r.get('league')!='nba' or r.get('prob_source')!='model':continue
    mk=r.get('market','').removeprefix('PROP:');start=r.get('start_utc');capture=r.get('frozen_at') or r.get('shown_at') or snap['created_at'];p=r.get('model_prob')
    if mk not in MARKETS or not start or not capture or dt(capture)>=dt(start) or p is None:continue
    key=(r['event_id'],r.get('player'),mk,r.get('selection'),r.get('line'))
    if key in listseen:continue
    listseen.add(key);result,graded=grades[snap['id']][i]
    out.append(dict(id=f"list:{snap['id']}:{i}",event=str(r['event_id']),player=r.get('player'),side=r['selection'],league='nba',p=p,m=r.get('market_prob'),y=int(result=='win'),slate=day(start),cut=min(day(capture),day(start)),first=capture,graded_at=graded,market=mk,line=r['line'],saved_cal=r.get('cal_p'),source='frozen_list',model_version=r.get('model_version')))
 inventory['sources']=dict(Counter(r['source'] for r in out));inventory['exclusions']=dict(excluded)
 return out,cal,inventory

def build():
 rows,games,teams=load_boxes(); archive,snaps=injury.reports(teams);status=injury.Status(archive,snaps);lines=Lines();store=Store(status,lines)
 frozen=OUT/'B_contract_inputs.json'
 if frozen.exists():
  saved=json.loads(frozen.read_text());inputs,cal,inventory=saved['inputs'],saved['cal'],saved['inventory'];games.update(saved['games'])
 else:
  inputs,cal,inventory=contracts(games)
  frozen.write_text(json.dumps(dict(inputs=inputs,cal=cal,inventory=inventory,games=games),indent=1))
 names=defaultdict(set)
 for r in rows:names[norm_name(r['name'])].add(r['pid'])
 byday=defaultdict(list);cd=defaultdict(list)
 for r in rows:byday[r['date']].append(r)
 for r in inputs:cd[r['cut']].append(r)
 train=[];pred=[];ex=Counter()
 for cut in sorted(set(byday)|set(cd)):
  for r in cd[cut]:
   ids=names[norm_name(r['player'] or '')]
   if len(ids)!=1:ex['ambiguous_or_missing_player']+=1;continue
   g=games.get(r['event'])
   if not g:ex['missing_schedule']+=1;continue
   dec=min(dt(r['first']),dt(g['start'])-timedelta(minutes=30));pid=next(iter(ids))
   f=store.features(pid,g,cut,dec,r['line'])
   if f is None:ex['short_history_or_prior_team_not_in_schedule']+=1;continue
   assert f['prior_date']<cut
   j=ST.index(MARKETS[r['market']]);pred.append(dict(r,pid=pid,stat=ST[j],j=j,**f))
  batch=byday[cut]
  for r in batch:
   g=games[r['gid']];dec=dt(r['start'])-timedelta(minutes=30)
   f=store.features(r['pid'],g,cut,dec)
   if not f:continue
   assert f['prior_date']<cut
   r['injury_share']=f['injury_share']
   train.append(dict(date=cut,event=r['gid'],pid=r['pid'],actual=[r[s] for s in ST],**f))
  store.update(batch,games)
  if cut.endswith('-01') or cut==max(byday):print('features',cut,len(train),len(pred),flush=True)
 inventory.update(box_rows=len(rows),box_games=len(games),train_player_games=len(train),archive_injury_rows=len(archive),snapshot_injury_rows=len(snaps),matched_sources=dict(Counter(r['source'] for r in pred)),feature_exclusions=dict(ex),box_min=min(byday),box_max=max(byday))
 # Inputs frozen once so concurrent grades cannot change the analysis midway.
 with (OUT/'B_inputs.pkl').open('wb') as f:pickle.dump(dict(train=train,pred=pred,cal=cal,inventory=inventory),f)
 (OUT/'B_inventory.json').write_text(json.dumps(inventory,indent=2))
 return train,pred,cal,inventory

def fit_weights(train,cuts):
 dates=np.array([r['date'] for r in train]);x=np.array([r['x'] for r in train]);mu=np.array([r['mu'] for r in train]);y=np.clip((np.array([r['actual'] for r in train])-mu)/np.maximum(mu,1),-3,3)
 out={}
 for cut in cuts:
  mask=dates<cut;assert all(d<cut for d in dates[mask]);w={}
  for v in VAR:
   cols=list(range(20)) if v=='combined' else GROUPS[v];ws=[]
   for j in range(len(ST)):
    xx=x[mask,j][:,cols];yy=y[mask,j]
    ws.append(np.linalg.solve(xx.T@xx+100*np.eye(len(cols)),xx.T@yy).tolist() if len(yy)>=200 else [0.]*len(cols))
   w[v]=ws
  out[cut]=dict(weights=w,n=int(mask.sum()),last_train=max(dates[mask],default=None))
 return out

def binary(mu,line,j):
 shape=SHAPES[j];d=nbinom(shape,shape/(shape+max(.05,mu)));over=d.sf(math.floor(line));under=d.cdf(math.ceil(line)-1)
 return float(np.clip(over/max(1e-12,over+under),1e-6,1-1e-6))

def predictions(train,pred,cal):
 cuts=sorted({r['cut'][:7]+'-01' for r in pred});params=fit_weights(train,cuts);provenance=[]
 for slate in sorted({r['slate'] for r in pred}):
  tests=[r for r in pred if r['slate']==slate];cutoff=min(dt(r['first']) for r in tests)
  old=[r for r in cal if r['slate']<slate and r['graded_at'] and dt(r['graded_at'])<cutoff]
  cp=fc.fit(old);provenance.append(dict(slate=slate,n=len(old),max_date=max((r['slate'] for r in old),default=None),first_test=cutoff.isoformat()))
  for r in tests:
   # Immutable saved model is the anchor; recipe replay uses no future calibration file.
   r['model_incumbent']=fc.apply(cp,r);r['candidate']={};r['candidate_raw']={};r['shift']={}
   w=params[r['cut'][:7]+'-01']['weights'];j=r['j'];mu=r['mu'][j];a=binary(mu,r['line'],j)
   for v in VAR:
    cols=list(range(20)) if v=='combined' else GROUPS[v];delta=float(np.clip(np.dot(np.array(r['x'][j])[cols],w[v][j]),-.3,.3))
    b=binary(mu*(1+delta),r['line'],j);shift=(logit(b)-logit(a))*(1 if r['side']=='over' else -1)
    raw=float(expit(logit(np.clip(r['p'],1e-6,1-1e-6))+shift));r['candidate_raw'][v]=raw;r['candidate'][v]=fc.apply(cp,dict(r,p=raw));r['shift'][v]=float(shift)
 (OUT/'B_parameters.json').write_text(json.dumps(dict(fits=params,calibration_provenance=provenance),indent=2))
 (OUT/'B_predictions.json').write_text(json.dumps(pred,indent=1))
 return pred

def loss(y,p):
 p=np.clip(p,1e-9,1-1e-9);return -y*np.log(p)-(1-y)*np.log1p(-p)

def ci(events,values):
 events=np.asarray(events);values=np.asarray(values);ids,ix=np.unique(events,return_inverse=True);s=np.bincount(ix,weights=values);n=np.bincount(ix);rng=np.random.default_rng(20261030);v=[]
 if len(ids)<2:return None
 for k in range(0,4000,200):
  draws=rng.integers(len(ids),size=(200,len(ids)));v.extend((s[draws].sum(axis=1)/n[draws].sum(axis=1)).tolist())
 return np.quantile(v,[.025,.975]).tolist()

def reliability(y,p):
 p=np.asarray(p);y=np.asarray(y);bins=[]
 for k in range(10):
  mask=np.minimum((p*10).astype(int),9)==k;n=int(mask.sum());bins.append(dict(decile=k,n=n,mean_p=float(p[mask].mean()) if n else None,hit=float(y[mask].mean()) if n else None))
 return dict(ece=sum(b['n']*abs(b['mean_p']-b['hit']) for b in bins if b['n'])/len(y),deciles=bins)

def top10(rs,a,b):
 # Resample games jointly; membership selected once within each date, retaining all ties deterministically.
 ta=[];tb=[]
 for d in sorted({r['slate'] for r in rs}):
  ix=[i for i,r in enumerate(rs) if r['slate']==d];ta+=sorted(ix,key=lambda i:(-a[i],str(rs[i]['id'])))[:10];tb+=sorted(ix,key=lambda i:(-b[i],str(rs[i]['id'])))[:10]
 events=sorted({r['event'] for r in rs});s=[]
 for e in events:s.append([sum(rs[i]['y'] for i in ta if rs[i]['event']==e),sum(rs[i]['event']==e for i in ta),sum(rs[i]['y'] for i in tb if rs[i]['event']==e),sum(rs[i]['event']==e for i in tb)])
 s=np.asarray(s);rng=np.random.default_rng(20261030);v=[]
 if len(events)>1:
  while len(v)<4000:
   d=s[rng.integers(len(s),size=(200,len(s)))].sum(axis=1);good=(d[:,1]>0)&(d[:,3]>0);v.extend((d[good,2]/d[good,3]-d[good,0]/d[good,1]).tolist())
 return dict(n_before=len(ta),n_after=len(tb),hit_before=float(np.mean([rs[i]['y'] for i in ta])),hit_after=float(np.mean([rs[i]['y'] for i in tb])),hit_gain_ci=np.quantile(v[:4000],[.025,.975]).tolist() if v else None,valid_bootstrap_draws=min(len(v),4000))

def score(rs,v,comparator='model_incumbent'):
 y=np.array([r['y'] for r in rs]);a=np.array([r[comparator] for r in rs]);b=np.array([r['candidate'][v] for r in rs]);ev=[r['event'] for r in rs];br=(a-y)**2-(b-y)**2;ll=loss(y,a)-loss(y,b)
 return dict(n=len(rs),games=len(set(ev)),dates=sorted({r['slate'] for r in rs}),brier_before=float(np.mean((a-y)**2)),brier_after=float(np.mean((b-y)**2)),brier_gain=float(br.mean()),brier_ci=ci(ev,br),logloss_before=float(loss(y,a).mean()),logloss_after=float(loss(y,b).mean()),logloss_gain=float(ll.mean()),logloss_ci=ci(ev,ll),reliability_before=reliability(y,a),reliability_after=reliability(y,b),hit_before=float(y.mean()),hit_after=float(y.mean()),top10=top10(rs,a,b))

def evaluate(pred,inventory):
 results={}
 for v in VAR:
  # Unchanged rows never dilute the affected cohort.
  primary=[r for r in pred if r['source']=='pick_log' and abs(r['candidate'][v]-r['model_incumbent'])>1e-10]
  panels={}
  cohorts={'affected_primary':primary}
  for side in ('over','under'):
   cohorts[side]=[r for r in primary if r['side']==side]
   for stat in ST:cohorts[side+'_'+stat]=[r for r in primary if r['side']==side and r['stat']==stat]
  for day_ in sorted({r['slate'] for r in primary}):cohorts['date_'+day_]=[r for r in primary if r['slate']==day_]
  for source in ('forecast_v1','forecast_v2','frozen_list'):
   cohorts[source]=[r for r in pred if r['source']==source and abs(r['candidate'][v]-r['model_incumbent'])>1e-10]
  for name,rs in cohorts.items():
   if rs:panels[name]=score(rs,v)
  saved=[r for r in primary if r['saved_cal'] is not None]
  if saved:panels['saved_calibration_comparator']=score(saved,v,'saved_cal')
  raw=[dict(r,model_incumbent=r['p'],candidate=r['candidate_raw']) for r in primary]
  if raw:panels['saved_raw_comparator']=score(raw,v)
  # Joint losses and independent side/stat safety. Selection diagnostic cannot waive either loss.
  def passes(z):return z['brier_ci'] is not None and z['logloss_ci'] is not None and min(z['brier_ci'])>0 and min(z['logloss_ci'])>0
  required=[name for name in panels if name=='affected_primary' or name in ('over','under') or name.startswith(('over_','under_','date_'))]
  metric=bool(required) and all(passes(panels[name]) for name in required)
  # Saved cal comparator and full live-distribution feature integration are mandatory provenance guards.
  provenance=bool(saved) and len(saved)==len(primary)
  top=panels.get('affected_primary',{}).get('top10',{}).get('hit_gain_ci');rank=top is not None and top[0]>=0
  pooled=panels.get('affected_primary')
  results[v]=dict(promoted=False,primary_joint_loss_gate=bool(pooled and passes(pooled)),metric_gate=metric,archived_current_incumbent_complete=provenance,top10_gate=bool(rank),panels=panels,required_panels=required,reason='Research-only until paired loss, per-stat/side safety, ranking and incumbent-provenance gates pass. Archived saved calibration and chronological current-recipe replay are distinct comparators.')
  print('scored',v,panels.get('affected_primary',{}).get('brier_gain'),metric,flush=True)
 (OUT/'B_results.json').write_text(json.dumps(dict(parameters='B_PROTOCOL.md',bootstrap_draws=4000,seed=20261030,inventory=inventory,features=results),indent=2))
 return results

if __name__=='__main__':
 if '--reuse' in sys.argv:
  d=pickle.loads((OUT/'B_inputs.pkl').read_bytes());train,pred,cal,inventory=[d[k] for k in ('train','pred','cal','inventory')]
 else:train,pred,cal,inventory=build()
 pred=predictions(train,pred,cal);evaluate(pred,inventory)
