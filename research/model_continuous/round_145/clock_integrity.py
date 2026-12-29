#!/usr/bin/env python3
"""Check snapshot chronology and threshold consistency in the saved replay."""
import gzip, json
from collections import Counter, defaultdict
from pathlib import Path
import pandas as pd

src='research/model_continuous/round_125/live_clock_rows.csv.gz'
d=pd.read_csv(src, dtype={'gid':str,'pid':str})
order={'Q1':0,'Q2':1,'Q3':2,'Q4_last6':3}
d['order']=d.bucket.map(order)
assert not d.order.isna().any()
d=d.sort_values(['gid','pid','market','order'])
counts=Counter(); keys=['gid','pid','market']; groups=d.groupby(keys,sort=False)
counts['groups']=groups.ngroups
counts['missing_or_duplicate_bucket_groups']=int(((groups.size()!=4) | (groups.bucket.nunique()!=4)).sum())
for field,op,key in [('current','negative','decreasing_current_groups'),('remaining','nonnegative','nondecreasing_remaining_groups')]:
 diff=groups[field].diff(); bad=diff.lt(0) if op=='negative' else diff.ge(0)
 counts[key]=int(bad.groupby([d[k] for k in keys]).any().sum())
for field in ('threshold','y','pregame_mean'):
 counts['changing_'+field+'_groups']=int((groups[field].nunique(dropna=False)!=1).sum())
reached=d.current>=d.threshold
counts['observations']=len(d); counts['reached_observations']=int(reached.sum())
counts['reached_but_loss_observations']=int((reached & (d.y!=1)).sum())
counts['reached_nonunit_ignore_observations']=int((reached & (d.p_ignore!=1)).sum())
counts['reached_nonunit_clock_observations']=int((reached & (d.p_clock!=1)).sum())
out=dict(sorted(counts.items())); Path('research/model_continuous/round_145/clock_integrity.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
