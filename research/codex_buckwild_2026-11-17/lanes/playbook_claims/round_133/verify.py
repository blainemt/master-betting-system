#!/usr/bin/env python3
import csv, gzip, json, math, hashlib
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import pyarrow.dataset as ds

R=Path('/workspace/master-betting'); D=Path(__file__).resolve().parent
A=D.parent/'round_15/discovery_slice.csv.gz'; B=R/'research/grok_work/nba_edge_2026-11-24/b_bets.parquet'
r=json.loads((D/'results.json').read_text()); dates=['2026-11-06']+[f'2026-11-{i:02}' for i in range(10,15)]
cols=['date_pt','ticker','eid','side','mins_before','yes_bid','yes_ask','ask','ask_size','quote_stale_min']
t=ds.dataset(B,format='parquet').to_table(columns=cols,filter=ds.field('date_pt').isin(dates))
source=defaultdict(list)
for v in t.to_pylist():
 if v['ticker'] and v['ticker'].startswith('KXNBA3PT-') and v['ticker'].split('-')[-1] in ('1','2') and v['side'] in ('yes','no'):
  source[tuple(v[k] for k in ('ticker','side','date_pt','eid'))].append(v)
groups=defaultdict(list)
with gzip.open(A,'rt',newline='') as f:
 for v in csv.DictReader(f):
  if v['date_pt'] in dates and v['ticker'].startswith('KXNBA3PT-') and v['ticker'].split('-')[-1] in ('1','2'):
   groups[v['ticker']].append({k:v[k] for k in ('date_pt','ticker','eid','side','ask','yes_bid','yes_ask')})
counts={1:Counter(),2:Counter()}; games={1:set(),2:set()}; ds_={1:set(),2:set()}; sums=Counter()
for ticker, rows in sorted(groups.items()):
 assert len(rows)==2 and {v['side'] for v in rows}=={'yes','no'}
 assert len({(v['eid'],v['date_pt']) for v in rows})==1
 k=int(ticker.split('-')[-1]); games[k].add(rows[0]['eid']);ds_[k].add(rows[0]['date_pt']);sums[k]+=1
 for v in rows:
  found=source[tuple(v[z] for z in ('ticker','side','date_pt','eid'))]
  assert len(found)==1; z=found[0]
  assert all(abs(float(v[f])-float(z[f]))<=1e-9 for f in ('ask','yes_bid','yes_ask'))
  assert 15<=z['mins_before']<=480
  size=z['ask_size']
  category='missing_or_nonfinite' if size is None or not math.isfinite(size) else ('positive_at_least_one' if size>=1 else 'finite_below_one')
  counts[k][(v['side'],category)]+=1
for e in r['endpoints']:
 k=e['rung'];assert (e['pairs'],e['games'],e['dates'])==(sums[k],len(games[k]),len(ds_[k]))
 for side in ('yes','no'):
  for cat,val in e['size'][side].items(): assert counts[k][(side,cat)]==val
 expected=(counts[k][('yes','positive_at_least_one')]-counts[k][('no','positive_at_least_one')])/sums[k]
 assert abs(e['estimate_yes_minus_no']-expected)<1e-12
 assert 0<=e['p_two_sided']<=e['bh_q']<=e['by_q']<=1
for path,key in [(A,'csv_sha256'),(B,'parquet_sha256')]:
 assert hashlib.sha256(path.read_bytes()).hexdigest()==r[key]
assert len(groups)==r['audit']['candidate_pairs']==r['audit']['joined_pairs']
result={'passed':True,'independently_checked':'all 775 CSV pairs, unique exact-key price/lead joins, per-rung size categories and rates, source hashes, p/q ordering', 'limitations':'bootstrap intervals and centered p-values not independently recomputed; neither independent native-clock/size/settlement authentication nor outcome validation'}
(D/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
