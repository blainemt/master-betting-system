"""Validate selected-family routing, distributions, and frozen evaluation audit files."""
import json,math,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
reports=[]
for league,day in [('nba','2026-10-21'),('nhl','2026-10-21'),('nfl','2026-10-25')]:
 here=ROOT/f'models/v2/{league}';r=json.loads((here/'results.json').read_text());p=ROOT/f'data/predictions/{league}_{day}.json';d=json.loads(p.read_text());assert d['date']==day and d['league']==league and d['players'];n=0
 for name,player in d['players'].items():
  assert name and player['display'] and player['team']
  for market,x in player['markets'].items():
   assert x['family']==r['markets'][market]['chosen'],(league,market,x['family'])
   assert x['features_asof']<day and math.isfinite(x['mean'])
   if 'pmf' in x:assert all(math.isfinite(v) and 0<=v<=1 for v in x['pmf']) and .999<=sum(x['pmf'])<=1.000001,(league,name,market,sum(x['pmf']))
   else:
    q=x['quantiles'];assert len(q)==99 and all(math.isfinite(v) for v in q) and all(a<=b for a,b in zip(q,q[1:]))
   n+=1
 art=here/'artifacts/v3';assert (art/'completed.json').exists();guard=json.loads((art/'holdout_started.json').read_text());assert guard['selection_sha256']==hashlib.sha256((art/'selection.json').read_bytes()).hexdigest()
 # Original v2 report and all original pickles remain available alongside v3.
 original=json.loads((here/'results_v2.json').read_text())
 for market,e in r['markets'].items():
  assert (here/f'artifacts/{market}.pkl').exists() and (art/f'{market}.pkl').exists();assert original['markets'][market]['families'][original['markets'][market]['chosen']]['holdout']['logloss']==e['families'][e['v2_chosen']]['holdout']['logloss']
  for check in e['leakage_checks']:
   if check['name'].startswith('v3_'):assert check['passed'],(league,market,check)
  for f,v in e['families'].items():
   if f.startswith('v3_'):assert v['cv']['n']>0 and all(math.isfinite(v['cv'][m]) for m in ['logloss','brier','crps'])
 reports.append({'league':league,'date':day,'players':len(d['players']),'forecasts':n,'selection_hash_valid':True,'schema_and_mass_valid':True,'original_v2_holdout_metrics_preserved':True})
(ROOT/'models/v2/market/validation.json').write_text(json.dumps(reports,indent=2));print(json.dumps(reports,indent=2))
