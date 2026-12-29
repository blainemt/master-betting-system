#!/usr/bin/env python3
"""Independently reconstruct saved marks from the raw public listing receipts."""
import datetime,gzip,hashlib,json,math
from pathlib import Path
H=Path(__file__).resolve().parent
r=json.loads((H/'results.json').read_text()); s=r['summary']; checks=0
sources=[]
for name in ['pass1','pass2']:
 f=H/(name+'.json.gz');assert hashlib.sha256(f.read_bytes()).hexdigest()==s['hashes'][name];checks+=1
 with gzip.open(f,'rt') as z:p=json.load(z)
 sources.append(p)
assert (datetime.datetime.fromisoformat(sources[1]['reads'][0]['start_utc'])-datetime.datetime.fromisoformat(sources[0]['completed_utc'])).total_seconds()>=60;checks+=1
lookup=[]
for p in sources:
 d={}
 for resp in p['reads']:
  for e in resp.get('body',{}).get('events',[]):
   for m in e.get('markets',[]):d[m['ticker']]=m
 lookup.append(d)
def fee(p):return p+.07*p*(1-p)
for row in r['rows']:
 for k,side in [('route_yes','yes'),('route_no','no')]:
  for i,phase in enumerate(['first','second']):
   m=lookup[i][row[k]]; expected=float(m['yes_ask_dollars'] if side=='yes' else m['no_ask_dollars']);size=float(m['yes_ask_size_fp'] if side=='yes' else m['yes_bid_size_fp'])
   assert row[phase+'_'+side]==expected and row[phase+'_'+side+'_size']==size and m['status'] in ('active','open') and size>0;checks+=1
 for phase in ['first','second']:
  assert math.isclose(row[phase+'_d'],fee(row[phase+'_no'])-fee(row[phase+'_yes']),abs_tol=1e-12);checks+=1
 chosen='YES' if fee(row['first_yes'])<=fee(row['first_no']) else 'NO';assert row['selected_first']==chosen;checks+=1
 selected=row['second_'+chosen.lower()]; alt=row['second_'+('no' if chosen=='YES' else 'yes')]
 assert math.isclose(row['second_selected_saving'],fee(alt)-fee(selected),abs_tol=1e-12);checks+=1
 if selected+.01<1:assert math.isclose(row['stress_saving'],fee(alt)-fee(selected+.01),abs_tol=1e-12);checks+=1
for i,label in enumerate(['A','B']):
 rows=r['rows'][i::2];o=s['by_direction'][label]
 assert o['n']==len(rows) and math.isclose(o['second_mean_d'],sum(x['second_d'] for x in rows)/len(rows),abs_tol=1e-12);checks+=1
 assert o['negative']==sum(x['second_d']<0 for x in rows) and o['zero']==sum(x['second_d']==0 for x in rows) and o['positive']==sum(x['second_d']>0 for x in rows);checks+=1
out={'checks':checks,'status':'passed','limits':'Arithmetic and saved-field consistency only; not completeness, actual venue timestamps, team semantics, compatible rules, fills, or settlement.'}
(H/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
