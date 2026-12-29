#!/usr/bin/env python3
"""One-shot future public GET grader. Diagnostics only, not execution or verified rule parity."""
import datetime as dt,gzip,hashlib,json,math,time,urllib.parse,urllib.request
from pathlib import Path
H=Path(__file__).resolve().parent
CUT=dt.datetime(2026,12,2,12,tzinfo=dt.timezone.utc)
def now():return dt.datetime.now(dt.timezone.utc)
def get(t):
 rec={'ticker':t,'start_utc':now().isoformat()}
 try:
  url='https://api.elections.kalshi.com/trade-api/v2/markets/'+urllib.parse.quote(t,safe='')
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0'}),timeout=12) as f:raw=f.read(500001);rec['status']=f.status
  if len(raw)>500000:raise ValueError('oversize')
  rec['sha256']=hashlib.sha256(raw).hexdigest();rec['body']=json.loads(raw)
 except Exception as ex:rec['error']=type(ex).__name__+': '+str(ex)[:160]
 rec['end_utc']=now().isoformat();return rec
if now()<CUT:raise SystemExit('Settlement collection prohibited before cutoff.')
path=H/'settlement_receipts.json.gz'
if path.exists():raise SystemExit('Receipts already exist; no overwrite or retry.')
r=json.loads((H/'results.json').read_text()); rows=r['rows']; ticks=sorted({x[k] for x in rows for k in ('route_yes','route_no')});items=[]
for t in ticks:items.append(get(t));time.sleep(.15)
obj={'captured_utc':now().isoformat(),'results_sha256':hashlib.sha256((H/'results.json').read_bytes()).hexdigest(),'receipts':items}
with path.open('xb') as f:
 with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(json.dumps(obj,sort_keys=True,separators=(',',':')).encode())
lookup={x['ticker']:x.get('body',{}).get('market',{}) for x in items};out={}
for i,direction in enumerate(('A','B')):
 for phase in ('first','second'):
  for side in ('yes','no'):
   vals=[];missing=0;conflict=0;stress=[]
   for row in rows[i::2]:
    a=lookup[row['route_yes']];b=lookup[row['route_no']]
    if any(m.get('status') not in ('settled','finalized') or m.get('result') not in ('yes','no') for m in (a,b)):missing+=1;continue
    if a['result']==b['result']:conflict+=1;continue
    hit=int(a['result']=='yes');p=row[phase+'_'+side];c=p+.07*p*(1-p);vals.append((hit,p,c))
    if p+.01<1:
     q=p+.01;stress.append((hit,q+.07*q*(1-q)))
   n=len(vals)
   out[f'{direction}_{phase}_{side}']={'n':n,'unsettled_void_or_error':missing,'inconsistent_results':conflict,'hit_rate':sum(x[0] for x in vals)/n if n else None,'mean_ask':sum(x[1] for x in vals)/n if n else None,'ask_log_loss':sum(-x[0]*math.log(x[1])-(1-x[0])*math.log(1-x[1]) for x in vals)/n if n else None,'roi_fee_proxy':sum(x[0]-x[2] for x in vals)/sum(x[2] for x in vals) if n else None,'stress_n':len(stress),'stress_roi_fee_proxy':sum(h-c for h,c in stress)/sum(c for h,c in stress) if stress else None}
res={'results':out,'warning':'Conditional diagnostics only; rule parity, execution and actual fee rounding unverified; one date cannot satisfy inference gate. Inspect receipt rules and all missing outcomes before use.','receipts_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
(H/'settlement_diagnostic.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res))
