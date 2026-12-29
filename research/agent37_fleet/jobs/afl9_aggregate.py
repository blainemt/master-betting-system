#!/usr/bin/env python3
import sys,json,shutil,glob,subprocess,math
from pathlib import Path
import numpy as np,pandas as pd
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl9_fullboard_bust_and_fade'
B=O/'batch_main'
sys.path.insert(0,str(F/'jobs'))
import afl9_worker as w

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
 for p in sorted(B.glob('*/output/result.json')):
  d=json.load(open(p));s=int(d['shard']);R[s]=d
  dest=O/'shards'/f'{s:03d}';dest.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest/'result.json')
 assert set(R)==set(range(36)),sorted(R)
 rows=[]
 for s in sorted(R):
  assert R[s]['status']=='ok',s
  rows+=R[s]['ledger']
 L=pd.DataFrame(rows)
 assert not L.duplicated(['track','family','hypothesis']).any()
 L.insert(0,'ledger_id',[f'AFL9-{i+1:04d}' for i in range(len(L))])
 pp=pd.to_numeric(L.p_conservative,errors='coerce').fillna(1).to_numpy()
 L['bh_q']=bh(pp);L['bonferroni_p']=np.minimum(1,pp*len(L))
 L['track_bh_q']=np.nan;L['track_bonferroni_p']=np.nan
 for tr,idx in L.groupby('track').groups.items():
  idx=np.asarray(list(idx));L.loc[idx,'track_bh_q']=bh(pp[idx]);L.loc[idx,'track_bonferroni_p']=np.minimum(1,pp[idx]*len(idx))
 prev=sum(len(pd.read_csv(p,usecols=[0])) for p in glob.glob(str(F/'outputs/afl[1-8]*/multiple_testing_ledger.csv')))
 L['bonferroni_p_cumulative_available']=np.minimum(1,pp*(len(L)+prev))

 T={f'T{i}':{} for i in range(1,5)}
 T['T1']={'models':{},'drivers':{}}
 T['T2']={'results':{}}
 for s in sorted(R):
  d=R[s]['result'];tr=R[s]['track']
  if tr=='T1':
   T[tr]['models'].update(d['models']);T[tr]['drivers'].update(d.get('drivers',{}))
  elif tr=='T2':
   T[tr]['results'].update(d['results'])
   for k in ['coverage','target_coverage']:
    if k in d:T[tr].setdefault(k,{}).update(d[k])
  elif tr=='T3':T[tr][d['variant']]=d
  else:
   z=T[tr].setdefault(d['watchlist'],{'results':{}})
   z['results'].update(d['results'])
   for k in ['liquidity','daily']:
    if k in d:z[k]=d[k]

 # Paired comparisons on common dates for the three primary ticket variants.
 primary=['a_unfiltered','b_afl7_filtered','c_filtered_plus_veto']
 daily={v:{r['date']:r for r in T['T3'][v]['walkforward_rfq'].get('daily',[])} for v in T['T3']}
 common=sorted(set.intersection(*[set(daily[v]) for v in primary]))
 paired={'dates':len(common),'variants':{},'differences':{}}
 for v in T['T3']:
  ds=[d for d in common if d in daily[v]]
  if ds:
   paired['variants'][v]=dict(dates=len(ds),roi=float(np.mean([daily[v][d]['pay']-1 for d in ds])),
     hit_rate=float(np.mean([daily[v][d]['hit'] for d in ds])))
 for a,b in [('b_afl7_filtered','a_unfiltered'),('c_filtered_plus_veto','b_afl7_filtered'),('c_filtered_plus_veto','a_unfiltered')]:
  if len(common)>1:
   diff=np.array([daily[a][d]['pay']-daily[b][d]['pay'] for d in common])
   m=float(diff.mean());t,p=w.cluster(m,(diff-m)/len(diff),common)
   paired['differences'][f'{a} minus {b}']=dict(mean_roi_difference=m,t_date=t,p_date=p,dates=len(common))
   row={c:None for c in L.columns}
   row.update(version='AFL-9',track='T3',shard=-1,family='3leg_paired',hypothesis=f'{a} minus {b}',kind='diagnostic',
    effect=m,t_date=t,p_date=p,p_conservative=p,n=len(common),games=0,dates=len(common),shadow=False,forward=True,primary=False)
   L=pd.concat([L,pd.DataFrame([row])],ignore_index=True)
 T['T3']['paired_common_dates']=paired

 # Recompute corrections after adding paired diagnostics.
 L['ledger_id']=[f'AFL9-{i+1:04d}' for i in range(len(L))]
 pp=pd.to_numeric(L.p_conservative,errors='coerce').fillna(1).to_numpy()
 L['bh_q']=bh(pp);L['bonferroni_p']=np.minimum(1,pp*len(L))
 L['bonferroni_p_cumulative_available']=np.minimum(1,pp*(len(L)+prev))
 for tr,idx in L.groupby('track').groups.items():
  idx=np.asarray(list(idx));L.loc[idx,'track_bh_q']=bh(pp[idx]);L.loc[idx,'track_bonferroni_p']=np.minimum(1,pp[idx]*len(idx))

 reasons=[]
 for _,r in L.iterrows():
  why=[]
  if bool(r.shadow):why.append('NCAAB shadow or includes NCAAB')
  if r.kind!='strategy':why.append('diagnostic, not standalone strategy')
  if not bool(r.forward):why.append('not forward-only')
  if not finite(r.level_effect) or r.level_effect<=0:why.append('net ROI not positive')
  if not finite(r.t_game) or r.t_game<3:why.append('game t < 3')
  if not finite(r.t_date) or r.t_date<3:why.append('date t < 3')
  if r.bh_q>.05:why.append('BH q > 0.05')
  if r.bonferroni_p>.05:why.append('Bonferroni > 0.05')
  if not finite(r.ev_ex_top_payout) or r.ev_ex_top_payout<=0:why.append('not positive excluding top payout')
  if not finite(r.games) or r.games<30:why.append('<30 forward games')
  if not finite(r.dates) or r.dates<5:why.append('<5 forward dates')
  if finite(r.get('hit_rate')) and r.get('hit_rate')>=1:why.append('100% win artifact')
  if not finite(r.get('lodo_min')) or r.get('lodo_min')<=0:why.append('leave-one-date-out ROI not always positive')
  reasons.append('; '.join(why))
 L['promotion_failure_reason']=reasons
 L['promoted']=L.promotion_failure_reason.eq('')
 L.to_csv(O/'multiple_testing_ledger.csv',index=False)
 with open(O/'multiple_testing_ledger.jsonl','w') as f:
  for rec in L.to_dict('records'):
   f.write(json.dumps(w.clean_json(rec),default=str)+chr(10))

 batch=json.load(open(B/'summary.json'))
 status=json.loads(subprocess.check_output(['python3',str(F/'agent37_runner.py'),'status'],text=True))
 ids={j.get('instance_id') for j in batch['jobs']}
 remaining=[i['id'] for i in status['instances'] if i['id'] in ids]
 telemetry=dict(batch_id=batch['batch_id'],shards=len(batch['jobs']),
  succeeded=sum(j['status']=='succeeded' for j in batch['jobs']),
  deleted=sum(bool(j['deleted']) for j in batch['jobs']),
  runtime_seconds=batch['runtime_seconds'],
  estimated_cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in batch['jobs']),
  cleanup_errors=batch.get('cleanup_errors'),afl9_sandboxes_remaining=remaining,
  other_active_sandboxes=[i['id'] for i in status['instances'] if i['id'] not in ids],
  balance_usd=status['billing']['balance_usd'],auto_top_up_enabled=status['billing'].get('auto_top_up_enabled'))
 fold_overlap=sum(f['game_overlap'] for m in T['T1']['models'].values() for f in m['folds'])
 assert all(f['train_max']<f['test_min'] for m in T['T1']['models'].values() for f in m['folds'])
 verification=dict(shards_verified=len(R),max_game_date=max(r['data']['max_game_date'] for r in R.values()),
  rows_ge_2026_12_27=sum(r['data']['rows_ge_2026_12_27'] for r in R.values()),
  final_holdout_rows=sum(r['data']['final_holdout_rows'] for r in R.values()),
  games_spanning_dates=max(r['data']['games_spanning_dates'] for r in R.values()),
  fold_game_overlap=fold_overlap,protected_databases_staged=0)
 assert verification['max_game_date']<='2026-12-26' and verification['rows_ge_2026_12_27']==0 and fold_overlap==0
 mt=dict(tests=len(L),computable=int(L.p_conservative.notna().sum()),bh_pass=int((L.bh_q<=.05).sum()),
  bonferroni_pass=int((L.bonferroni_p<=.05).sum()),previous_available_tests=int(prev),promoted=int(L.promoted.sum()))
 meta=json.load(open(F/'jobs/afl9_inputs/inputs_meta.json'))
 summary=dict(version='AFL-9',research_only=True,batch=telemetry,verification=verification,inputs=meta,
  preregistration=json.load(open(F/'jobs/afl9_inputs/preregistration.json')),multiple_testing=mt,tracks=T)
 json.dump(w.clean_json(summary),open(O/'summary.json','w'),indent=1,default=str)
 watch=L[(L.primary.fillna(False).astype(bool)|L.track.eq('T4'))&~L.promoted & (pd.to_numeric(L.level_effect,errors='coerce')>0)]
 candidates=dict(version='AFL-9',promoted_count=int(L.promoted.sum()),
  promoted=w.clean_json(L[L.promoted].to_dict('records')),
  paper_watch=w.clean_json(watch.to_dict('records')),live_changes=False)
 json.dump(candidates,open(O/'candidates.json','w'),indent=1,default=str)
 print(json.dumps(dict(batch=telemetry,verification=verification,multiple_testing=mt),indent=2))

if __name__=='__main__':main()
