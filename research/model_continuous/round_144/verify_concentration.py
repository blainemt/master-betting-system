#!/usr/bin/env python3
"""Independent streaming/heap calculation, using standard library only."""
import csv,gzip,heapq,json,math
from pathlib import Path
p=Path('research/model_continuous/round_144'); expected=json.loads((p/'concentration.json').read_text())
k=math.ceil(expected['n']*.05); heap=[]; bs=ls=0.; n=0
with gzip.open('research/model_continuous/round_125/live_clock_rows.csv.gz','rt',newline='') as f:
 for n,r in enumerate(csv.DictReader(f),1):
  y=int(r['y']); c=float(r['p_clock']); i=float(r['p_ignore'])
  b=(c-y)**2-(i-y)**2
  c=min(.999,max(.001,c)); i=min(.999,max(.001,i))
  l=-math.log(c if y else 1-c)+math.log(i if y else 1-i)
  bs+=b; ls+=l
  item=(abs(l),-n,b,l)
  if len(heap)<k: heapq.heappush(heap,item)
  elif item[:2]>heap[0][:2]: heapq.heapreplace(heap,item)
assert n==expected['n']; ordered=sorted(heap,reverse=True)
assert abs(bs/n-expected['brier_difference'])<1e-12 and abs(ls/n-expected['log_loss_difference'])<1e-12
checks={}
for f in (.01,.05):
 z=ordered[:math.ceil(n*f)]; b=math.fsum(x[2] for x in z); l=math.fsum(x[3] for x in z); got=expected['top'][str(f)]
 assert len(z)==got['n'] and abs(l-got['log_loss_signed_sum'])<1e-7 and abs(b-got['brier_signed_sum'])<1e-7
 assert abs((bs-b)/(n-len(z))-got['brier_difference_remaining'])<1e-12
 assert abs((ls-l)/(n-len(z))-got['log_loss_difference_remaining'])<1e-12
 checks[str(f)]={'n':len(z),'signed_log_loss_sum':l,'signed_brier_sum':b}
res={'n':n,'pooled_brier_difference':bs/n,'pooled_log_loss_difference':ls/n,'top':checks,'matches':True}
(p/'concentration_verification.json').write_text(json.dumps(res,indent=2)+'\n'); print(json.dumps(res,indent=2))
