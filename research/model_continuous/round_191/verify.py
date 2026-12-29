#!/usr/bin/env python3
import hashlib,json,math
from pathlib import Path
D=Path(__file__).resolve().parent
source=(D.parent/'round_189/cohort.json').read_bytes();playbytes=(D/'prior_shots.json').read_bytes();S=json.loads(source);P=json.loads(playbytes);C=json.loads((D/'cohort.json').read_text());R=json.loads((D/'results.json').read_text())
assert hashlib.sha256(source).hexdigest()==R['sha256']['source'] and hashlib.sha256(playbytes).hexdigest()==R['sha256']['plays']
checked=0
for split in ('train','test'):
 expected=[]
 for s in S[split]:
  if s['h']:
   gid=s['box_features']['home']['meeting_id'];v=P.get(gid,{})
   if 'error' in v or v.get('header_id')!=gid or set(v.get('teams',[]))!={s['home_id'],s['away_id']} or v.get('play_count',0)<=0:continue
  expected.append(s)
 assert len(expected)==len(C[split])==R['splits'][split]['n']
 for s,r in zip(expected,C[split]):
  for k,v in s.items():assert r[k]==v
  found=[]
  if r['h']:
   ds=r['box_features'];p=P[ds['home']['meeting_id']];assert ds['home']['meeting_id']==ds['away']['meeting_id'];assert ds['home']['latest_date']<r['date'] and ds['away']['latest_date']<r['date']
   for item in p['blocks']:
    a=item['previous'];b=item['block']
    if a is None or b['type']!='Block Shot' or not a['shooting'] or a['scoring'] or 'miss' not in a['text'].lower() or b['period'] is None or b['clock'] is None or (a['period'],a['clock'])!=(b['period'],b['clock']) or len(a['participants'])!=1 or len(b['participants'])!=1:continue
    for side,other in (('home','away'),('away','home')):
     if b['team']==r[side+'_id'] and a['team']==r[other+'_id'] and b['participants'][0] in ds[side]['latest_minutes'] and a['participants'][0] in ds[other]['latest_minutes']:
      found.append({'block_id':b['id'],'shot_id':a['id'],'block_team':side,'blocker':b['participants'][0],'shooter':a['participants'][0]})
  attempts={'home':0,'away':0}
  if r['h']:
   for shot in p['shots']:
    assert shot['shooting'] and not shot['scoring'] and 'miss' in shot['text'].lower()
    if len(shot['participants'])==1:
     for side in ('home','away'):
      if shot['team']==r[side+'_id'] and shot['participants'][0] in ds[side]['latest_minutes']:attempts[side]+=1
  assert attempts==r['shots'] and found==r['encounters']
  hb=sum(e['block_team']=='home' for e in found); ab=sum(e['block_team']=='away' for e in found)
  assert abs(r['block_x']-(hb-ab)/10)<1e-12
  assert abs(r['x']-10*(hb/(10+attempts['away'])-ab/(10+attempts['home'])))<1e-12;checked+=1
 vals=C[split];u=R['splits'][split]
 assert len({r['game_id'] for r in vals})==u['games'] and sorted({r['date'] for r in vals})==u['dates'] and sum(r['y'] for r in vals)==u['hits'] and sum(r['h'] for r in vals)==u['prior_meeting'] and sum(r['x']!=0 for r in vals)==u['nonzero_x'] and sum(len(r['encounters']) for r in vals)==u['matched_events']
if isinstance(R['fit'],dict):
 for kind in ('comparator','candidate'):
  b=R['fit'][kind];grad=list(b)
  for r in C['train']:
   x=[1,r['h'],r['q'],r['z'],r['block_x']]+([r['x']] if kind=='candidate' else []);eta=math.log(r['mid']/(1-r['mid']))+sum(v*w for v,w in zip(x,b));p=1/(1+math.exp(-eta))
   for i in range(len(b)):grad[i]+=(p-r['y'])*x[i]
  assert math.sqrt(sum(g*g for g in grad))<1e-6
  for r in C['test']:
   x=[1,r['h'],r['q'],r['z'],r['block_x']]+([r['x']] if kind=='candidate' else []);eta=math.log(r['mid']/(1-r['mid']))+sum(v*w for v,w in zip(x,b));assert abs(1/(1+math.exp(-eta))-r[kind+'_191'])<1e-12
 for kind in ('candidate','comparator','mid','ask'):
  rows=C['test'];p=[r[kind+'_191'] if kind in ('candidate','comparator') else r[kind] for r in rows];brier=sum((v-r['y'])**2 for v,r in zip(p,rows))/len(rows);ll=sum(-r['y']*math.log(max(.001,min(.999,v)))-(1-r['y'])*math.log1p(-max(.001,min(.999,v))) for v,r in zip(p,rows))/len(rows)
  assert abs(brier-R['metrics'][kind]['brier'])<1e-12 and abs(ll-R['metrics'][kind]['logloss'])<1e-12
 for other in ('comparator','ask'):
  for metric in ('brier','logloss'):assert abs(R['candidate_minus'][other][metric]-(R['metrics']['candidate'][metric]-R['metrics'][other][metric]))<1e-12
out={'source_and_extraction_hash_match':True,'cohort_rows_checked':checked,'earlier_dates_event_pairs_attempts_gradient_predictions_and_loss_checked':True,'limitations':'Source game, price and grade selection and contemporaneous custody are not independently reconstructed; compact play extracts cannot prove source completeness, event ordering, shared-court exposure, defensive matchup or original receipts.'}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
