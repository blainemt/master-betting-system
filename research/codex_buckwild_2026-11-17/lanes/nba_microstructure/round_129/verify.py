from pathlib import Path
import json, gzip, csv, math
from collections import defaultdict, Counter
p=Path(__file__).resolve().parent
result=json.loads((p/'results.json').read_text())
key=lambda r:(r['gid'],r['name'],r['date_p'],r['split'])
lines=defaultdict(dict)
with gzip.open(p.parent/'round_37'/'selected_slice.csv.gz','rt',newline='') as f:
 for r in csv.DictReader(f):
  dt=r['date']
  split='a' if '2024-10-22'<=dt<='2025-04-13' else 'b' if '2025-10-21'<=dt<='2026-04-12' else None
  if split is None or r['market'] not in ('player_points','player_threes'): continue
  lines[(r['gid'],r['name'],dt,split)][r['market']]=(float(r['line']),int(float(r['y'])),r['event_id'],r['snapshot_ts'])
selected={}
for k,v in lines.items():
 if set(v)!= {'player_points','player_threes'}: continue
 a,b=v['player_points'],v['player_threes']
 if a[2:]!=b[2:]:continue
 if 3*math.ceil(b[0])>=math.ceil(a[0]):selected[k]=(a[1],b[1])
rows=defaultdict(dict)
with gzip.open(p.parent/'round_128'/'predictions.csv.gz','rt',newline='') as f:
 for r in csv.DictReader(f):
  k=key(r)
  if k in selected:rows[k][r['cell']]=r
assert set(rows)==set(selected)
assert all(set(v)=={'OO','OU','UO','UU'} for v in rows.values())
assert all(not(a==0 and b==1) for a,b in selected.values())
counts=Counter(k[3] for k in rows)
assert all(counts[s]==result['eligible_by_split'][s]['pairs'] for s in ['a','b'])
inverted=sum(float(v['OO']['q'])>float(v['OO']['p']) for v in rows.values())
assert inverted==result['inverted_marginals']
assert result['status']=='insufficient_coverage' and result['tests_run']==0
out={'independent_csv_recount':dict(counts),'matched_pairs':len(rows),'logical_violations':0,'marginal_inversions':inverted,'formal_score_tests_run':0,'note':'Direct raw CSV identity/line check; assumes original selection and does not validate contract rules or prices.'}
(p/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out))
