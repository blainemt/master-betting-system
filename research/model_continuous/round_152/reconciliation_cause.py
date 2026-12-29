#!/usr/bin/env python3
"""Inspect old unpriced replay reconciliation; no model or holdout changes."""
from pathlib import Path
import collections,json
import pandas as pd

root=Path('research/model_continuous/round_152')
a=pd.read_csv('research/model_continuous/round_151/reconciliation_rows.csv.gz',dtype={'gid':str,'pid':str})
box=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','pts','reb','ast','tpm']].copy()
box['gid']=box.gid.astype(str); box['pid']=box.pid.astype(str)
a=a.merge(box,on=['gid','pid'],validate='many_to_one')
fields=('pts','reb','ast','tpm'); ix={'pts':('pts',),'reb':('reb',),'ast':('ast',),'tpm':('tpm',),'pra':('pts','reb','ast')}
rows=[]; candidates=collections.Counter(); examples=[]; total_makes=0
for gid,g in a.groupby('gid',sort=True):
 plays=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']
 original=collections.defaultdict(collections.Counter); adjusted=collections.defaultdict(collections.Counter)
 prev_h=prev_a=0
 for e in plays:
  ids=e.get('ath') or []; s=e.get('x') or ''; low=s.lower(); typ=e.get('t') or ''
  h=e.get('h'); away=e.get('a')
  valid=isinstance(h,(int,float)) and isinstance(away,(int,float)) and isinstance(prev_h,(int,float)) and isinstance(prev_a,(int,float))
  dh=h-prev_h if valid else None; da=away-prev_a if valid else None
  if ids:
   pid=str(ids[0])
   if ' makes ' in s:
    total_makes+=1
    val=1 if 'free throw' in low else 3 if ('three point' in low or 'three pointer' in low) else 2
    delta3=valid and sorted((dh,da))==[0,3]
    flag=val==2 and delta3
    if flag:
     candidates[gid]+=1
     if len(examples)<12: examples.append({'gid':gid,'period':e.get('p'),'clock':e.get('c'),'text':s,'before':[prev_h,prev_a],'after':[h,away],'athlete':pid})
    for obj,v in ((original,val),(adjusted,3 if flag else val)):
     obj[pid]['pts']+=v
     if v==3: obj[pid]['tpm']+=1
     if ' assists)' in s and len(ids)>=2: obj[str(ids[1])]['ast']+=1
   if typ in ('Defensive Rebound','Offensive Rebound') and ' rebound' in low:
    original[pid]['reb']+=1; adjusted[pid]['reb']+=1
  prev_h=h; prev_a=away
 for row in g.itertuples(index=False):
  mismatch=any(original[row.pid][k]!=getattr(row,k) for k in ix[row.market])
  assert mismatch==bool(row.excluded)
  after=any(adjusted[row.pid][k]!=getattr(row,k) for k in ix[row.market])
  if row.market=='pra': delta=sum(original[row.pid][k]-getattr(row,k) for k in ix[row.market])
  else: delta=original[row.pid][row.market]-getattr(row,row.market)
  rows.append((gid,row.pid,row.market,row.excluded,int(after),delta))
r=pd.DataFrame(rows,columns=['gid','pid','market','excluded','adjusted_excluded','signed_delta'])
assert len(r)==len(a)
out={'description':'Retrospective score-change audit; score deltas are not authenticated contemporaneous receipts and can be corrections. Post-hoc alternative is diagnostic only.','games':int(r.gid.nunique()),'records':len(r),'all_original_makes':total_makes,'ambiguous_makes_with_3point_score_jump':sum(candidates.values()),'games_with_candidates':len(candidates),'sample_events':examples,'markets':{}}
for m,g in r.groupby('market'):
 e=g[g.excluded==1]; fixed=e[e.adjusted_excluded==0]; newly=g[(g.excluded==0)&(g.adjusted_excluded==1)]
 out['markets'][m]={'records':len(g),'excluded':len(e),'excluded_games':int(e.gid.nunique()),'signed_delta':{str(k):int(v) for k,v in e.signed_delta.value_counts().sort_index().items()},'would_reconcile_by_score_jump_heuristic':len(fixed),'would_reconcile_games':int(fixed.gid.nunique()),'new_mismatches_from_heuristic':len(newly),'remaining_mismatches':int(g.adjusted_excluded.sum())}
r.to_csv(root/'reconciliation_deltas.csv.gz',index=False,compression='gzip')
(root/'reconciliation_cause.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2,sort_keys=True))
