#!/usr/bin/env python3
import sys,json,shutil,glob,subprocess,math
from pathlib import Path
import numpy as np,pandas as pd
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl8_fullboard_3leg_rollover'
B=O/'batch_main'
sys.path.insert(0,str(F/'jobs'))
import afl8_worker as w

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
 assert set(R)==set(range(36))
 rows=[]
 for s in sorted(R):
  assert R[s]['status']=='ok'
  rows+=R[s]['ledger']
 L=pd.DataFrame(rows)
 L.insert(0,'ledger_id',[f'AFL8-{i+1:04d}' for i in range(len(L))])
 pp=pd.to_numeric(L.p_conservative,errors='coerce').fillna(1).to_numpy()
 L['bh_q']=bh(pp);L['bonferroni_p']=np.minimum(1,pp*len(L))
 L['track_bh_q']=np.nan;L['track_bonferroni_p']=np.nan
 for tr,idx in L.groupby('track').groups.items():
  idx=np.asarray(list(idx));L.loc[idx,'track_bh_q']=bh(pp[idx]);L.loc[idx,'track_bonferroni_p']=np.minimum(1,pp[idx]*len(idx))
 prev=sum(len(pd.read_csv(p)) for p in glob.glob(str(F/'outputs/afl[1-7]*/multiple_testing_ledger.csv')))
 L['bonferroni_p_cumulative_available']=np.minimum(1,pp*(len(L)+prev))
 reasons=[]
 for _,r in L.iterrows():
  why=[]
  if bool(r.shadow):why.append('NCAAB shadow or includes NCAAB')
  if r.kind!='strategy':why.append('not a standalone forward strategy test')
  if not bool(r.forward):why.append('not forward-only')
  if not finite(r.level_effect) or r.level_effect<=0:why.append('net ROI not positive')
  if not finite(r.t_game) or r.t_game<3:why.append('game t < 3')
  if not finite(r.t_date) or r.t_date<3:why.append('date t < 3')
  if r.bh_q>.05:why.append('BH q > 0.05')
  if r.bonferroni_p>.05:why.append('Bonferroni > 0.05')
  if not finite(r.ev_ex_top_payout) or r.ev_ex_top_payout<=0:why.append('not positive excluding top payout')
  if r.games<30:why.append('<30 forward games')
  if r.dates<5:why.append('<5 forward dates')
  reasons.append('; '.join(why))
 L['promotion_failure_reason']=reasons
 L['promoted']=L.promotion_failure_reason.eq('')
 L.to_csv(O/'multiple_testing_ledger.csv',index=False)
 with open(O/'multiple_testing_ledger.jsonl','w') as f:
  for rec in L.to_dict('records'):f.write(json.dumps(w.clean_json(rec),default=str)+'\n')

 batch=json.load(open(B/'summary.json'))
 status=json.loads(subprocess.check_output(['python3',str(F/'agent37_runner.py'),'status'],text=True))
 ids={j.get('instance_id') for j in batch['jobs']}
 remaining=[i['id'] for i in status['instances'] if i['id'] in ids]
 telemetry=dict(batch_id=batch['batch_id'],shards=len(batch['jobs']),
  succeeded=sum(j['status']=='succeeded' for j in batch['jobs']),
  deleted=sum(bool(j['deleted']) for j in batch['jobs']),
  runtime_seconds=batch['runtime_seconds'],
  estimated_cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in batch['jobs']),
  cleanup_errors=batch.get('cleanup_errors'),afl8_sandboxes_remaining=remaining,
  other_active_sandboxes=[i['id'] for i in status['instances'] if i['id'] not in ids],
  balance_usd=status['billing']['balance_usd'],auto_top_up_enabled=status['billing'].get('auto_top_up_enabled'))
 verification=dict(shards_verified=len(R),max_game_date=max(r['data']['max_game_date'] for r in R.values()),
  rows_ge_2026_12_27=sum(r['data']['rows_ge_2026_12_27'] for r in R.values()),
  final_holdout_rows=sum(r['data']['final_holdout_rows'] for r in R.values()),
  games_spanning_dates=max(r['data']['games_spanning_dates'] for r in R.values()),protected_databases_staged=0)
 assert verification['max_game_date']<='2026-12-26' and verification['rows_ge_2026_12_27']==0

 T1={};T2={};T3={};T4={}
 for s in sorted(R):
  d=R[s]['result']
  if s<10:T1.update(d)
  elif s<20:
   T2.update(d['groups'])
   if 'contrasts' in d:T2['_contrasts']=d['contrasts']
   if 'decisions' in d:T2['_adaptive_decisions']=d['decisions']
  elif s<28:T3[f"{d['pool']} | {d['selector']}"]=d
  else:T4[f"{d['dataset']} | {d['scope']}"]=d

 # Attach multiple-testing values to calibration results.
 cal=L[L.family=='T2_calibration'].set_index('hypothesis')
 reliable=[]
 for label,g in T2.items():
  if label.startswith('_') or not g.get('legs'):continue
  key=label+' | calibration edge above +0.52pp'
  if key in cal.index:
   c=cal.loc[key]
   g['edge_bh_q']=float(c.bh_q);g['edge_bonferroni_p']=float(c.bonferroni_p)
   g['reliable_edge']=bool(not g['shadow'] and g['edge_pp']>=.52 and g['games']>=30 and g['dates']>=5
      and finite(c.t_game) and finite(c.t_date) and c.t_game>=3 and c.t_date>=3 and c.bh_q<=.05 and c.bonferroni_p<=.05)
   if g['reliable_edge']:reliable.append(label)

 mt=dict(tests=len(L),computable=int(L.p_conservative.notna().sum()),bh_pass=int((L.bh_q<=.05).sum()),
   bonferroni_pass=int((L.bonferroni_p<=.05).sum()),previous_available_tests=int(prev),
   promoted=int(L.promoted.sum()),reliable_calibration_edges=reliable)
 meta=json.load(open(F/'jobs/afl8_inputs/inputs_meta.json'))
 summary=dict(version='AFL-8',research_only=True,batch=telemetry,verification=verification,inputs=meta,
   preregistration=json.load(open(F/'jobs/afl8_inputs/preregistration.json')),multiple_testing=mt,
   tracks=dict(T1=T1,T2=T2,T3=T3,T4=T4))
 json.dump(w.clean_json(summary),open(O/'summary.json','w'),indent=1,default=str)
 watch=L[L.primary.fillna(False).astype(bool)&~L.promoted]
 candidates=dict(version='AFL-8',promoted_count=int(L.promoted.sum()),
   promoted=w.clean_json(L[L.promoted].to_dict('records')),
   paper_watch=w.clean_json(watch.to_dict('records')),live_changes=False)
 json.dump(candidates,open(O/'candidates.json','w'),indent=1,default=str)
 print(json.dumps(dict(batch=telemetry,verification=verification,multiple_testing=mt),indent=2))

if __name__=='__main__':main()
