#!/usr/bin/env python3
"""Independent streaming reconstruction of grouped snapshot invariants."""
import csv, gzip, json
from collections import defaultdict, Counter
from pathlib import Path
p='research/model_continuous/round_125/live_clock_rows.csv.gz'
groups=defaultdict(list); c=Counter(); bucket_order=['Q1','Q2','Q3','Q4_last6']
with gzip.open(p,'rt',newline='') as f:
 for row in csv.DictReader(f):
  groups[(row['gid'],row['pid'],row['market'])].append(row); c['observations']+=1
  if int(row['current'])>=int(row['threshold']):
   c['reached_observations']+=1
   for field,key in [('y','reached_but_loss_observations'),('p_ignore','reached_nonunit_ignore_observations'),('p_clock','reached_nonunit_clock_observations')]:
    if float(row[field])!=1: c[key]+=1
for rows in groups.values():
 c['groups']+=1
 if len(rows)!=4 or sorted(x['bucket'] for x in rows)!=sorted(bucket_order): c['missing_or_duplicate_bucket_groups']+=1
 rows.sort(key=lambda r:bucket_order.index(r['bucket']))
 if any(int(a['current'])>int(b['current']) for a,b in zip(rows,rows[1:])): c['decreasing_current_groups']+=1
 if any(float(a['remaining'])<=float(b['remaining']) for a,b in zip(rows,rows[1:])): c['nondecreasing_remaining_groups']+=1
 for field in ('threshold','y','pregame_mean'):
  if len({r[field] for r in rows})!=1:c['changing_'+field+'_groups']+=1
keys=['missing_or_duplicate_bucket_groups','decreasing_current_groups','nondecreasing_remaining_groups','changing_threshold_groups','changing_y_groups','changing_pregame_mean_groups','reached_but_loss_observations','reached_nonunit_ignore_observations','reached_nonunit_clock_observations']
for k in keys:c[k]+=0
result=dict(sorted(c.items())); first=json.loads(Path('research/model_continuous/round_145/clock_integrity.json').read_text()); assert first==result,(first,result)
Path('research/model_continuous/round_145/clock_integrity_verification.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
