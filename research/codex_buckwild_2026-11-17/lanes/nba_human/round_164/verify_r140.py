#!/usr/bin/env python3
import base64, gzip, hashlib, json, math, sys
from pathlib import Path
p=Path(__file__).resolve().parent
files=list(p.glob('grade_*.json.gz'))
if len(files)!=1: raise SystemExit('expected exactly one grade artifact')
d=json.load(gzip.open(files[0], 'rt'))
assert len(d['receipts'])==2*len(d['rows'])==10
assert all(hashlib.sha256(base64.b64decode(x['body_b64'])).hexdigest()==x['sha256'] for x in d['receipts'])
ind=[]
for row, mr, er in zip(d['rows'],d['receipts'][::2],d['receipts'][1::2]):
 m=json.loads(base64.b64decode(mr['body_b64']))['market']; h=json.loads(base64.b64decode(er['body_b64']))['header']; c=h['competitions'][0]
 assert h['id']==row['game_id'] and m['ticker']==row['market']['ticker'] and m['status'] in ('finalized','settled') and c['status']['type']['completed']
 assert float(m['floor_strike'])==row['market']['threshold']
 teams={x['team']['abbreviation'] for x in c['competitors']}; ticker=m['ticker'].split('-')[1]
 assert all(t in ticker for t in teams), (teams,ticker)
 total=sum(int(x['score']) for x in c['competitors']); y=int(total>row['market']['threshold'])
 assert (m['result']=='yes')==bool(y) and row['y']==y
 assert abs(row['midpoint']-(row['market']['yes_ask']+1-row['market']['no_ask'])/2)<1e-12
 assert abs(row['forecast_minus']-(row['midpoint']-.03))<1e-12 and abs(row['forecast_plus']-(row['midpoint']+.03))<1e-12
 ind.append({'game_id':h['id'],'teams':sorted(teams),'total':total,'threshold':row['market']['threshold'],'y':y})
fee=lambda p:.07*p*(1-p)
ll=lambda p,y:-y*math.log(p)-(1-y)*math.log(1-p)
for slot in d['slots']:
 f, kind=slot['name'].split('-',1); r=[x for x in d['rows'] if x['flags'][f]]
 assert slot['n']==len(r) and slot['p']==slot['bh_q']==slot['by_q']==1
 if not r:continue
 if kind.startswith('model-'):
  z='forecast_'+kind.split('-')[1]; loss=sum(ll(x[z],x['y']) for x in r)/len(r); brier=sum((x[z]-x['y'])**2 for x in r)/len(r)
  assert abs(slot['model_logloss']-loss)<1e-12 and abs(slot['model_brier']-brier)<1e-12
 else:
  ps=[x['market'][kind.lower()+'_ask'] for x in r]; ys=[x['y'] if kind=='YES' else 1-x['y'] for x in r]
  cost=sum(v+fee(v) for v in ps); net=sum(ys)-cost; stress=sum(v+.01+fee(v+.01) for v in ps)
  assert abs(slot['roi']-net/cost)<1e-12 and abs(slot['stress_roi']-(sum(ys)-stress)/stress)<1e-12
  print(f"{f} {kind} hits={sum(ys)}/{len(ys)} net={net:.6f} cost={cost:.6f} stress_net={sum(ys)-stress:.6f} stress_cost={stress:.6f}")
print(json.dumps({'receipts_hashes_valid':True,'five_games_final_scores_match_market':ind,'all_12_slots_reconciled':True},sort_keys=True))
