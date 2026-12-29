#!/usr/bin/env python3
import sys,json,shutil,glob,subprocess
from pathlib import Path
import numpy as np,pandas as pd
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl12_steam_maker_and_leadlag'
sys.path.insert(0,str(F/'jobs'))
import afl12_worker as w

def bh(p):
 p=np.asarray(p,float);n=len(p);order=np.argsort(p);q=np.empty(n);prev=1.
 for rank in range(n-1,-1,-1):
  i=order[rank];prev=min(prev,p[i]*n/(rank+1));q[i]=prev
 return q

def finite(x):
 try:return x is not None and np.isfinite(float(x))
 except Exception:return False

def main():
 R={}
 for p in sorted((O/'batch_main').glob('*/output/result.json')):
  d=json.load(open(p));s=int(d['shard']);assert s not in R
  R[s]=d
  dest=O/'shards'/f'{s:03d}';dest.mkdir(parents=True,exist_ok=True)
  shutil.copy2(p,dest/'result.json')
  for extra in p.parent.glob('*.parquet'):shutil.copy2(extra,O/extra.name)
 for p in sorted((O/'batch_retry').glob('*/output/result.json')):
  d=json.load(open(p));s=int(d['shard']);assert s not in R
  R[s]=d
  dest=O/'shards'/f'{s:03d}';dest.mkdir(parents=True,exist_ok=True)
  shutil.copy2(p,dest/'result.json')
 assert set(R)==set(range(36)),sorted(R)
 rows=[]
 for s in sorted(R):rows+=R[s]['ledger']
 L=pd.DataFrame(rows)
 # Retain repeated overall evaluations from paired shards, with distinct identifiers.
 dup=L.duplicated(['track','family','hypothesis'],keep='first')
 L.loc[dup,'hypothesis']=L.loc[dup,'hypothesis']+'|repeat shard '+L.loc[dup,'shard'].astype(str)
 dup=L.duplicated(['track','family','hypothesis'],keep=False)
 assert not dup.any()
 L.insert(0,'ledger_id',[f'AFL12-{i+1:05d}' for i in range(len(L))])
 pp=pd.to_numeric(L.p_conservative,errors='coerce').fillna(1).to_numpy()
 L['bh_q']=bh(pp);L['bonferroni_p']=np.minimum(1,pp*len(L))
 prev=sum(len(pd.read_csv(p,usecols=[0])) for p in glob.glob(str(F/'outputs/afl*/multiple_testing_ledger.csv')) if 'afl12_' not in p)
 L['bonferroni_p_cumulative_available']=np.minimum(1,pp*(len(L)+prev))
 L['track_bh_q']=np.nan;L['track_bonferroni_p']=np.nan
 for tr,idx in L.groupby('track').groups.items():
  idx=np.asarray(list(idx));L.loc[idx,'track_bh_q']=bh(pp[idx]);L.loc[idx,'track_bonferroni_p']=np.minimum(1,pp[idx]*len(idx))

 reasons=[]
 for r in L.to_dict('records'):
  why=[]
  if bool(r['shadow']):why.append('NCAAB shadow or includes NCAAB')
  if r['kind']!='strategy':why.append('diagnostic or optimistic/hypothetical execution')
  if not bool(r['forward']):why.append('not forward-only')
  if not finite(r['level_effect']) or r['level_effect']<=0:why.append('net ROI not positive')
  if not finite(r['t_game']) or r['t_game']<3:why.append('game t < 3')
  if not finite(r['t_date']) or r['t_date']<3:why.append('date t < 3')
  if r['bh_q']>.05:why.append('BH q > 0.05')
  if r['bonferroni_p']>.05:why.append('Bonferroni > 0.05')
  if not finite(r['ev_ex_top_payout']) or r['ev_ex_top_payout']<=0:why.append('not positive excluding top payout')
  if not finite(r['games']) or r['games']<30:why.append('<30 forward games')
  if not finite(r['dates']) or r['dates']<5:why.append('<5 forward dates')
  if finite(r.get('hit_rate')) and r.get('hit_rate')>=1:why.append('100% win artifact')
  if r['track']=='T3' and (not finite(r.get('seasons')) or r.get('seasons',0)<2):why.append('not evaluated across multiple seasons')
  if r['track']=='T3' and r.get('price_type')!='real_sportsbook':why.append('not real sportsbook prices')
  for half in ['first_half_roi','second_half_roi']:
   if not finite(r.get(half)) or r[half]<=0:why.append(half+' not positive')
  if not finite(r.get('lodo_min')) or r.get('lodo_min')<=0:why.append('leave-one-date-out ROI not always positive')
  reasons.append('; '.join(why))
 L['promotion_failure_reason']=reasons
 L['promoted']=L.promotion_failure_reason.eq('')
 L.to_csv(O/'multiple_testing_ledger.csv',index=False)
 with open(O/'multiple_testing_ledger.jsonl','w') as f:
  for rec in L.to_dict('records'):f.write(json.dumps(w.clean_json(rec),default=str)+'\n')

 status=json.loads(subprocess.check_output(['python3',str(F/'agent37_runner.py'),'status'],text=True))
 d=json.load(open(O/'batch_main/summary.json'))
 ids={j.get('instance_id') for j in d['jobs']}
 telemetry=dict(batch_id=d['batch_id'],shards=len(d['jobs']),succeeded=sum(j['status']=='succeeded' for j in d['jobs']),
  deleted=sum(bool(j['deleted']) for j in d['jobs']),runtime_seconds=d['runtime_seconds'],
  estimated_cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in d['jobs']),cleanup_errors=d.get('cleanup_errors'),
  afl12_sandboxes_remaining=[i['id'] for i in status['instances'] if i['id'] in ids],
  other_active_sandboxes=[i['id'] for i in status['instances'] if i['id'] not in ids],
  balance_usd=status['billing']['balance_usd'],auto_top_up_enabled=status['billing'].get('auto_top_up_enabled'))
 dates=[];bad=0
 for r in R.values():
  for fn,info in r['verification'].items():
   for c,v in info['dates'].items():
    bad+=v['rows_ge_2026_12_27']
    if v['max']:dates.append(v['max'])
 folds=[f for r in R.values() for f in r['folds']]
 assert all(f['train_max']<f['test_min'] and f['game_overlap']==0 for f in folds)
 pre=json.load(open(F/'outputs/afl12_staging_cloud/summary.json'))
 telemetry['staging_batch_id']=pre['batch_id']
 telemetry['staging_cost_usd']=sum(float(j.get('estimated_cost_usd') or 0) for j in pre['jobs'])
 telemetry['total_cost_usd']=telemetry['estimated_cost_usd']+telemetry['staging_cost_usd']
 telemetry['staging_cleanup_errors']=pre.get('cleanup_errors')
 retry=json.load(open(O/'batch_retry/summary.json'))
 telemetry['initial_succeeded']=telemetry['succeeded']
 telemetry['retry_batch_id']=retry['batch_id']
 telemetry['retry_succeeded']=sum(j['status']=='succeeded' for j in retry['jobs'])
 telemetry['retry_cost_usd']=sum(float(j.get('estimated_cost_usd') or 0) for j in retry['jobs'])
 telemetry['retry_cleanup_errors']=retry.get('cleanup_errors')
 telemetry['succeeded']+=telemetry['retry_succeeded']
 telemetry['deleted']+=sum(bool(j['deleted']) for j in retry['jobs'])
 telemetry['total_cost_usd']+=telemetry['retry_cost_usd']
 rids={j.get('instance_id') for j in retry['jobs']}
 telemetry['afl12_sandboxes_remaining'] += [i['id'] for i in status['instances'] if i['id'] in rids]
 telemetry['cleanup_errors']=list(telemetry['cleanup_errors'] or [])+list(retry.get('cleanup_errors') or [])
 verification=dict(shards_verified=len(R),max_game_date=max(dates),rows_ge_2026_12_27=bad,final_holdout_rows=bad,
  walk_forward_folds=len(folds),fold_game_overlap=sum(f['game_overlap'] for f in folds),protected_databases_staged=0)
 assert verification['max_game_date']<='2026-12-26' and bad==0

 T={'T1':{'cells':[]},'T2':{'cells':[],'coverage':{}},'T3':{'cells':[],'coverage':[],'unpriced':[]},'T4':{}}
 for s in range(36):
  r=R[s]['results']
  if s<14:T['T1']['cells']+=r['cells']
  elif s<22:
   T['T2']['cells']+=r['cells'];T['T2']['coverage'][str(s)]=r['coverage']
  elif s<29:
   T['T3']['cells']+=r['cells'];T['T3']['coverage']+=r['coverage']
  elif s==29:T['T3']['unpriced']=r['unpriced']
  else:T['T4'][str(s)]=r
 mt=dict(tests=len(L),computable=int(L.p_conservative.notna().sum()),bh_pass=int((L.bh_q<=.05).sum()),
  bonferroni_pass=int((L.bonferroni_p<=.05).sum()),previous_available_tests=int(prev),promoted=int(L.promoted.sum()),
  by_track={str(k):int(v) for k,v in L.track.value_counts().sort_index().items()})
 meta=json.load(open(F/'jobs/afl12_inputs/inputs_meta.json'))
 summary=dict(version='AFL-12',research_only=True,batch=telemetry,verification=verification,inputs=meta,
  preregistration=json.load(open(F/'jobs/afl12_inputs/preregistration.json')),multiple_testing=mt,tracks=T)
 json.dump(w.clean_json(summary),open(O/'summary.json','w'),indent=1,default=str)
 watch=L[(L.kind=='strategy')&(pd.to_numeric(L.level_effect,errors='coerce')>0)&~L.promoted&L.forward.astype(bool)&~L.shadow.astype(bool)].copy()
 watch['_t']=watch[['t_game','t_date']].min(axis=1)
 watch=watch.sort_values('_t',ascending=False).drop(columns='_t')
 candidates=dict(version='AFL-12',promoted_count=int(L.promoted.sum()),promoted=w.clean_json(L[L.promoted].to_dict('records')),
  paper_watch=w.clean_json(watch.head(60).to_dict('records')),live_changes=False)
 json.dump(candidates,open(O/'candidates.json','w'),indent=1,default=str)
 print(json.dumps(dict(batch=telemetry,verification=verification,multiple_testing=mt),indent=2))

if __name__=='__main__':main()
