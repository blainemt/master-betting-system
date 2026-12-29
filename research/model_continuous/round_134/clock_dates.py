#!/usr/bin/env python3
"""Date-level aggregation of the previously scored historical clock replay."""
import csv, gzip, json, math
from collections import defaultdict
from pathlib import Path
src=Path('research/model_continuous/round_125/live_clock_rows.csv.gz')
out=Path('research/model_continuous/round_134/clock_dates.json')
dates=defaultdict(lambda: [0,0.0,0.0,set()])
with gzip.open(src,'rt',newline='') as f:
 for r in csv.DictReader(f):
  y=int(r['y']); p=float(r['p_clock']); q=float(r['p_ignore'])
  pc=max(.001,min(.999,p)); qc=max(.001,min(.999,q))
  b=(p-y)**2-(q-y)**2
  ll=-math.log(pc if y else 1-pc)+math.log(qc if y else 1-qc)
  a=dates[r['date']]; a[0]+=1; a[1]+=b; a[2]+=ll; a[3].add(r['gid'])
rows=[{'date':day,'n':a[0],'games':len(a[3]),'brier_difference':a[1]/a[0],'log_loss_difference':a[2]/a[0]} for day,a in sorted(dates.items())]
def summary(key):
 vals=[r[key] for r in rows]
 return {'negative':sum(x<0 for x in vals),'zero':sum(x==0 for x in vals),'positive':sum(x>0 for x in vals),'equal_date_mean':math.fsum(vals)/len(vals)}
result={'n':sum(r['n'] for r in rows),'dates':len(rows),'first_date':rows[0]['date'],'last_date':rows[-1]['date'],'brier':summary('brier_difference'),'log_loss':summary('log_loss_difference'),'rows':rows,'n_ask':0,'method':'Existing exposed replay; equal weight per date; clock-minus-ignore, lower is better; log probabilities clipped to [0.001,0.999].'}
out.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2))
