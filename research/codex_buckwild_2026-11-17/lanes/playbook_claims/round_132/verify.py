#!/usr/bin/env python3
import csv,gzip,json,math,statistics
from pathlib import Path
H=Path(__file__).resolve().parent
res=json.loads((H/'results.json').read_text()); d={}
allowed={'2026-11-06','2026-11-10','2026-11-11','2026-11-12','2026-11-13','2026-11-14'}
with gzip.open(H.parent/'round_15/discovery_slice.csv.gz','rt',newline='') as f:
 for x in csv.DictReader(f):
  if x['date_pt'] not in allowed: continue
  p=x['ticker'].split('-')
  if p[0]=='KXNBA3PT' and p[-1] in ('1','2'): d.setdefault(x['ticker'],[]).append(x)
checks=0; mismatches=0
for c in res['cells']:
 items=[]
 for ticker,rows in d.items():
  if int(ticker.split('-')[-1])!=c['rung'] or len(rows)!=2: continue
  a={x['side']:x for x in rows}
  if set(a)!={'yes','no'}: continue
  y=a['yes']; n=a['no']; w=round(100*(float(y['yes_ask'])-float(y['yes_bid'])))
  group='narrow' if w<=res['width_medians_cents'][str(c['rung'])] else 'wide'
  if group!=c['group']: continue
  if not math.isclose(float(y['ask']),float(y['yes_ask']),abs_tol=1e-9) or not math.isclose(float(n['ask']),1-float(y['yes_bid']),abs_tol=1e-9): mismatches+=1
  items.append((float(y['y']),float(y['mid']),float(n['y']),float(n['ask'])))
 assert len(items)==c['n']; checks+=1
 resid=statistics.mean(y-m for y,m,_,_ in items)
 net=statistics.mean(y-p-math.ceil(100*.07*p*(1-p)-1e-12)/100 for _,_,y,p in items)
 assert math.isclose(resid,c['yes_mid_residual'],abs_tol=1e-12); checks+=1
 assert math.isclose(net,c['no_net'],abs_tol=1e-12); checks+=1
for e in res['endpoints']:
 a=next(c for c in res['cells'] if c['rung']==e['rung'] and c['group']=='narrow')
 b=next(c for c in res['cells'] if c['rung']==e['rung'] and c['group']=='wide')
 assert math.isclose(e['estimate'],b[e['metric']]-a[e['metric']],abs_tol=1e-12); checks+=1
p=sorted(x['p'] for x in res['endpoints']); m=len(p); h=sum(1/i for i in range(1,m+1))
for e in res['endpoints']:
 i=p.index(e['p']); bh=min(1,min(p[j]*m/(j+1) for j in range(i,m))); by=min(1,min(p[j]*m*h/(j+1) for j in range(i,m)))
 assert math.isclose(e['bh_q'],bh,abs_tol=1e-12) and math.isclose(e['by_q'],by,abs_tol=1e-12); checks+=2
out={'arithmetic_checks_passed':checks,'paired_side_ask_identity_mismatches':mismatches,'note':'Independent point, fee and multiplicity check only; does not rerun bootstrap, independently validate game IDs, data exclusions, timing, depth or settlement.'}
(H/'verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
