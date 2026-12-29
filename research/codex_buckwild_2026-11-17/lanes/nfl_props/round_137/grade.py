#!/usr/bin/env python3
"""Post-embargo all-or-nothing public settlement grader; no orders."""
import datetime as dt
from zoneinfo import ZoneInfo
# Guard must execute before file and network access.
if dt.datetime.now(dt.timezone.utc)<dt.datetime(2026,12,9,12,tzinfo=ZoneInfo('America/Los_Angeles')).astimezone(dt.timezone.utc):
 print('EMBARGO: no data files or network read before Dec 9 12:00 PT');raise SystemExit(2)
import hashlib,json,math,urllib.parse,urllib.request
from pathlib import Path
H=Path(__file__).resolve().parent
summary=json.loads((H/'capture_retry_summary.json').read_text()); verification=json.loads((H/'verification.json').read_text()); candidates=summary['candidates']; checks={r['target']:r['qualified'] for r in verification['rows']}
if hashlib.sha256((H/'receipt_retry.json.gz').read_bytes()).hexdigest()!=summary['receipt_sha256'] or any(not checks.get(x['target']) for x in candidates):raise SystemExit('BLOCKED: receipt or rule verification')
if len({x['target'] for x in candidates})!=len(candidates):raise SystemExit('BLOCKED: duplicate target')
settled=[]
for x in candidates:
 u='https://api.elections.kalshi.com/trade-api/v2/markets/'+urllib.parse.quote(x['target'],safe='')
 try:
  with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'paper-research/1.0'}),timeout=15) as r: body=r.read(1000000); data=json.loads(body)['market']
 except Exception:raise SystemExit('BLOCKED: settlement request failed')
 if data.get('status') not in ('finalized','settled') or data.get('result') not in ('yes','no') or data.get('ticker')!=x['target']:raise SystemExit('BLOCKED: settlement not final binary')
 settled.append((x,data['result'],hashlib.sha256(body).hexdigest()))
if len(settled)!=len(candidates) or not settled:raise SystemExit('BLOCKED: incomplete cohort')
out={'settled':len(settled),'games':len({x['game'] for x,_,_ in settled}),'computed_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'status':'descriptive only: discovery schedule cannot meet 30 games; no inferred edge','settlement_hashes':[{'ticker':x['target'],'sha256':h} for x,_,h in settled],'sides':{}}
for side in ('yes','no'):
 terms=[]
 for x,result,_ in settled:
  y=int(result==side);p=x['yes_p'] if side=='yes' else 1-x['yes_p'];q=x[side+'_ask'];fee=.07*q*(1-q);stress=q+.01
  if stress>=1:raise SystemExit('BLOCKED: +1c stress reaches 1')
  terms.append({'y':y,'p':p,'q':q,'fee':fee,'stressed_cost':stress+.07*stress*(1-stress),'ceilfee':math.ceil(fee*100-1e-12)/100})
 n=len(terms);avg=lambda key:sum(z[key] for z in terms)/n
 ll=lambda p,y: -y*math.log(max(.001,min(.999,p)))-(1-y)*math.log(max(.001,min(.999,1-p)))
 cost=sum(z['q']+z['fee'] for z in terms);stresscost=sum(z['stressed_cost'] for z in terms);ceilcost=sum(z['q']+z['ceilfee'] for z in terms);hits=sum(z['y'] for z in terms)
 out['sides'][side]={'hits':hits,'mean_model':avg('p'),'mean_ask':avg('q'),'hit_rate':avg('y'),'model_log_loss':sum(ll(z['p'],z['y']) for z in terms)/n,'ask_log_loss':sum(ll(z['q'],z['y']) for z in terms)/n,'model_brier':sum((z['p']-z['y'])**2 for z in terms)/n,'ask_brier':sum((z['q']-z['y'])**2 for z in terms)/n,'net_per_contract':(hits-cost)/n,'roi':(hits-cost)/cost,'roi_plus_cent':(hits-stresscost)/stresscost,'roi_ceil_cent_fee':(hits-ceilcost)/ceilcost,'confidence_interval':None,'p_value':None,'bh_q':None,'by_q':None}
with (H/'settled_results.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
print(json.dumps({'graded':len(settled),'status':out['status']}))
