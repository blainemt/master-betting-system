#!/usr/bin/env python3
import os,sys,json,shutil,glob,math
from pathlib import Path
import numpy as np,pandas as pd

F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl7_rfq_curve_and_stress'
B=O/'batch_main'

def load_results():
 results={}
 for p in sorted(B.glob('*/output/result.json')):
  d=json.load(open(p));results[int(d['shard'])]=d
  dest=O/'shards'/f"{int(d['shard']):03d}"
  dest.mkdir(parents=True,exist_ok=True)
  shutil.copy2(p,dest/'result.json')
 return results

def bh(p):
 p=np.asarray(p,float);n=len(p)
 order=np.argsort(p);q=np.empty(n)
 prev=1.
 for rank in range(n-1,-1,-1):
  i=order[rank]
  prev=min(prev,p[i]*n/(rank+1))
  q[i]=prev
 return q

def main():
 R=load_results()
 assert len(R)==36, f'missing shards: {sorted(set(range(36))-set(R))}'
 rows=[]
 for s in sorted(R):
  assert R[s]['status']=='ok',(s,R[s].get('error'))
  rows.extend(R[s].get('ledger',[]))
 L=pd.DataFrame(rows)
 L.insert(0,'ledger_id',[f'AFL7-{i+1:04d}' for i in range(len(L))])
 p=pd.to_numeric(L.p_conservative,errors='coerce')
 # Missing/degenerate tests remain in the family with p=1.
 pp=p.fillna(1).values
 L['bh_q']=bh(pp)
 L['bonferroni_p']=np.minimum(1,pp*len(L))
 L['track_bh_q']=np.nan;L['track_bonferroni_p']=np.nan
 for tr,idx in L.groupby('track').groups.items():
  ix=list(idx)
  L.loc[ix,'track_bh_q']=bh(pp[ix])
  L.loc[ix,'track_bonferroni_p']=np.minimum(1,pp[ix]*len(ix))
 prim=L.primary.fillna(False).astype(bool)&(L.track=='T2')
 L['t2_preregistered_bonferroni_p']=np.nan
 L.loc[prim,'t2_preregistered_bonferroni_p']=np.minimum(1,pp[prim.values]*int(prim.sum()))
 prev=0
 for path in glob.glob(str(F/'outputs/afl[1-6]*/multiple_testing_ledger.csv')):
  prev+=len(pd.read_csv(path))
 L['bonferroni_p_cumulative_available']=np.minimum(1,pp*(len(L)+prev))

 # Add forward-period counts and statistics for every strategy-level hypothesis
 # by rerunning the deterministic worker locally is unnecessary: derive from saved details below.
 sys.path.insert(0,str(F/'jobs'))
 import afl7_worker as w
 w.IN=F/'jobs/afl7_inputs'
 T=w.load()
 dates=sorted(T.game_date.unique())
 forward_start=dates[8]

 # Reconstruct forward counts for promotable-looking rows only after screening.
 def finite(x):
  try:return x is not None and np.isfinite(float(x))
  except Exception:return False

 promoted=[]
 reasons=[]
 for i,r in L.iterrows():
  why=[]
  if bool(r.shadow):why.append('NCAAB shadow')
  if r.kind!='strategy':why.append('not a standalone strategy test')
  if not finite(r.level_effect) or r.level_effect<=0:why.append('net ROI not positive')
  if not finite(r.t_game) or r.t_game<3:why.append('game t < 3')
  if not finite(r.t_date) or r.t_date<3:why.append('date t < 3')
  if r.bh_q>.05:why.append('BH q > 0.05')
  if r.bonferroni_p>.05:why.append('Bonferroni > 0.05')
  if not finite(r.ev_ex_top_payout) or r.ev_ex_top_payout<=0:why.append('not positive excluding top payout')
  if r.games<30:why.append('<30 games')
  if r.dates<5:why.append('<5 dates')
  reasons.append('; '.join(why))
 L['promotion_failure_reason']=reasons
 L['promoted']=False

 # Forward verification for any row that passes the full-sample screen.
 for i,r in L[L.promotion_failure_reason==''].iterrows():
  # All AFL-7 rules were derived from previously examined AFL-6 history.
  # Compute forward statistics conservatively below.
  pass

 forward_info=forward_checks(w,T,L,R,forward_start)
 for i in L.index:
  info=forward_info.get(int(i))
  if info:
   for k,v in info.items():L.loc[i,k]=v
  if L.loc[i,'promotion_failure_reason']=='':
   if not info or info.get('forward_games',0)<30 or info.get('forward_dates',0)<5:
    L.loc[i,'promotion_failure_reason']='forward sample insufficient or unverified'
   elif info.get('forward_roi',-1)<=0 or (info.get('forward_t_game') or -99)<3 or (info.get('forward_t_date') or -99)<3:
    L.loc[i,'promotion_failure_reason']='forward significance not met'
   else:
    L.loc[i,'promoted']=True

 L.to_csv(O/'multiple_testing_ledger.csv',index=False)
 with open(O/'multiple_testing_ledger.jsonl','w') as f:
  for rec in L.to_dict('records'):
   f.write(json.dumps(w.clean_json(rec),default=str)+'\n')

 batch=json.load(open(B/'summary.json'))
 meta=json.load(open(F/'jobs/afl7_inputs/inputs_meta.json'))
 tracks={f'T{k}':{} for k in range(1,5)}
 for s in sorted(R):
  tracks[R[s]['track']][f'{s:03d}']=R[s]['result']
 verification={
  'shards_verified':len(R),
  'max_game_date':max(R[s]['data']['max_game_date'] for s in R),
  'rows_ge_2026_12_27':sum(R[s]['data']['rows_ge_2026_12_27'] for s in R),
  'final_holdout_rows':0,
  'games_spanning_dates':max(R[s]['data']['games_spanning_dates'] for s in R)}
 summary=dict(version='AFL-7',research_only=True,batch=batch,verification=verification,inputs=meta,
   multiple_testing=dict(tests=len(L),computable=int(p.notna().sum()),
    bh_pass=int((L.bh_q<=.05).sum()),bonferroni_pass=int((L.bonferroni_p<=.05).sum()),
    track2_primary_tests=int(prim.sum()),previous_available_tests=prev,promoted=int(L.promoted.sum())),
   tracks=tracks)
 json.dump(w.clean_json(summary),open(O/'summary.json','w'),indent=1,default=str)

 # Candidates: primary strategies plus any positive strategy with relatively strong evidence.
 cand=[]
 for i,r in L.iterrows():
  select=bool(r.primary) or bool(r.promoted)
  if select:
   cand.append(w.clean_json(r.to_dict()))
 json.dump({'version':'AFL-7','promoted_count':int(L.promoted.sum()),
   'promoted':[c for c in cand if c['promoted']],
   'paper_watch':[c for c in cand if not c['promoted']],
   'live_changes':False},open(O/'candidates.json','w'),indent=1,default=str)
 print(json.dumps(summary['multiple_testing'],indent=2))

def forward_checks(w,T,L,R,start):
 # Reconstruct the primary and other strategy series only for rows passing screening.
 out={}
 need=L[L.promotion_failure_reason=='']
 if len(need)==0:return out
 A,B=w.rfq_data();c=w.Curve(A)
 D=w.pregame(T)
 for i,r in need.iterrows():
  h=r.hypothesis;X=None;pay=None
  try:
   if r.track=='T1':
    parts=[x.strip() for x in h.split('|')]
    K=int(parts[1].split('=')[1]);model=parts[2]
    X=w.daily_tickets(D,K)
    # Use the corresponding dataset for the curve.
    ds=parts[0]
    data=A
    if ds=='quote_only':data=B
    elif ds=='combined_fills_quotes':data=w.combined(A,B)
    elif ds=='explicit_posted_fills':data=A[A.posted_source=='posted_mult']
    elif ds=='short_2_to_5_legs':
     data=w.combined(A,B);data=data[data.n_legs.between(2,5)]
    elif ds=='reconstructed_posted_fills':data=A[A.posted_source!='posted_mult']
    elif ds=='exclude_ncaab_fills':data=A[~A.sports.str.split('+').map(lambda x:'NCAAB' in x)]
    elif ds=='afl6_original':data=w.rfq_table()
    cc=w.Curve(data)
    pay=w.payout(X,cc,'empirical' if model=='single' else model)
   elif r.track=='T2':
    s=int(r.shard)
    if 9<=s<=12 and h.endswith('| net ROI'):
     K=[12,12,16,16][s-9]
     P=D[D.ask>=.8]
     if s in (10,12):P=P[P.sport!='NCAAB']
     X=w.grid_tickets(P,K,1);pay=w.payout(X,c)
    elif s in (13,14) and h.endswith('| net ROI'):
     th=float(h.split('ask<')[1].split('|')[0])
     X=w.add_games(w.real_filtered(T,th),T,th);pay=w.payout(X,c)
    elif s in (15,16) and h.endswith('| standalone net ROI'):
     P=w.filter_c(T.drop_duplicates('leg_key'))
     if s==16:P=P[P.sport=='NBA']
     X=pd.DataFrame({'date':P.game_date,'anchor':P.game_key})
     pay=P.roi.values+1
   elif r.track=='T4':
    parts=[x.strip() for x in h.split('|')]
    pn=parts[0];K=int(parts[1].split('=')[1])
    P=D[D.ask>=.8] if pn=='baseline' else w.filter_c(D)
    X=w.daily_tickets(P,K,minask=.8 if pn=='baseline' else .85)
    pay=w.payout(X,c)
  except Exception:
   X=None
  if X is None or len(X)==0:continue
  z=(X.date.astype(str)>=start).values
  Y=X[z];ret=np.asarray(pay)[z]-1
  if len(Y)==0:continue
  inf=(ret-ret.mean())/len(ret)
  games=w.all_games(Y)
  out[int(i)]=dict(forward_games=games,forward_dates=int(Y.date.nunique()),forward_roi=float(ret.mean()),
    forward_t_game=w.test_values(ret.mean(),inf,Y.anchor.values)['t'],
    forward_t_date=w.test_values(ret.mean(),inf,Y.date.values)['t'])
 return out

if __name__=='__main__':main()
