#!/usr/bin/env python3
"""Compare final reconciliation before/after saved structured shot values; no live asks."""
import collections, csv, gzip, json
from pathlib import Path
import pandas as pd
R=Path('research/model_continuous/round_157')
prior=Path('research/model_continuous/round_153')
gids=json.loads((prior/'shot_crosscheck.json').read_text())['sample_game_ids']
assert len(gids)==len(set(gids))==40
shots={}
with gzip.open(prior/'shot_crosscheck_rows.jsonl.gz','rt') as f:
 for line in f:
  r=json.loads(line); k=(r['gid'],r['period'],r['clock'],r['text'],r['athlete'])
  assert k not in shots,k
  shots[k]=r
sel=pd.read_csv('research/model_continuous/round_151/reconciliation_rows.csv.gz',dtype={'gid':str,'pid':str})
sel=sel[sel.gid.isin(gids)].copy()
box=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','pts','reb','ast','tpm']].copy()
box['gid']=box.gid.astype(str); box['pid']=box.pid.astype(str); box=box[box.gid.isin(gids)]
assert not box.duplicated(['gid','pid']).any()
sel=sel.merge(box,on=['gid','pid'],validate='many_to_one'); assert sel[['pts','reb','ast','tpm']].notna().all().all()
indices={'pts':('pts',),'reb':('reb',),'ast':('ast',),'tpm':('tpm',),'pra':('pts','reb','ast')}
cov=collections.Counter(); orig=collections.defaultdict(collections.Counter); new=collections.defaultdict(collections.Counter); used=set()
for gid in gids:
 for p in json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']:
  ids=p.get('ath') or []
  if not ids: continue
  pid=str(ids[0]); text=p.get('x') or ''; low=text.lower(); key=(gid,p.get('p'),p.get('c'),text,pid)
  if ' makes ' in text:
   old=1 if 'free throw' in low else 3 if ('three point' in low or 'three pointer' in low) else 2
   r=shots.get(key); cov['made_shots']+=1
   if r is None: cov['missing_record']+=1; val=old
   elif r['match_count']!=1: cov['nonunique_or_unmatched']+=1; val=old
   elif r.get('score_value') not in (1,2,3): cov['invalid_value']+=1; val=old
   else:
    assert key not in used; used.add(key); assert old==r['parser_value']
    val=r['score_value']; cov['unique_structured']+=1; cov['changed_shots']+=int(old!=val)
   for target,v in ((orig,old),(new,val)):
    target[(gid,pid)]['pts']+=v
    target[(gid,pid)]['tpm']+=int(v==3)
    if ' assists)' in text and len(ids)>=2: target[(gid,str(ids[1]))]['ast']+=1
  if p.get('t') in ('Defensive Rebound','Offensive Rebound') and ' rebound' in low:
   orig[(gid,pid)]['reb']+=1; new[(gid,pid)]['reb']+=1
assert cov['made_shots']==len(shots)
rows=[]
for r in sel.itertuples(index=False):
 key=(r.gid,r.pid); fields=indices[r.market]
 before=int(any(getattr(r,k)!=orig[key][k] for k in fields)); after=int(any(getattr(r,k)!=new[key][k] for k in fields))
 assert before==r.excluded,(key,r.market,before,r.excluded)
 rows.append({'gid':r.gid,'pid':r.pid,'market':r.market,'before_excluded':before,'after_excluded':after,**{f'box_{k}':getattr(r,k) for k in ('pts','reb','ast','tpm')},**{f'old_{k}':orig[key][k] for k in ('pts','reb','ast','tpm')},**{f'new_{k}':new[key][k] for k in ('pts','reb','ast','tpm')}})
with gzip.open(R/'structured_rows.csv.gz','wt',newline='') as f:
 w=csv.DictWriter(f,fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
def summarize(a):
 c=collections.Counter((r['before_excluded'],r['after_excluded']) for r in a)
 return {'n':len(a),'original_included':c[0,0]+c[0,1], 'original_excluded':c[1,0]+c[1,1], 'excluded_to_included':c[1,0], 'included_to_excluded':c[0,1], 'still_excluded':c[1,1], 'still_included':c[0,0], 'after_excluded':c[0,1]+c[1,1]}
out={'games':len(gids),'coverage':dict(cov),'groups':{'all':summarize(rows),**{m:summarize([r for r in rows if r['market']==m]) for m in indices}},'method':'40 fixed games; saved uniquely matched same-source ESPN shot values; final full-game stat reconciliation only, not a live prefix or market test'}
(R/'structured_reconciliation.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
