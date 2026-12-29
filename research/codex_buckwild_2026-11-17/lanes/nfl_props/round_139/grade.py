#!/usr/bin/env python3
"""Post-embargo, complete-cohort scorer. Requires verified binary venue settlements."""
import datetime as dt, sys
from zoneinfo import ZoneInfo
if len(sys.argv)!=2 or sys.argv[1] not in ('discovery','validation'):raise SystemExit('use grade.py discovery|validation')
block=sys.argv[1]
release={'discovery':dt.datetime(2026,12,30,12,tzinfo=ZoneInfo('America/Los_Angeles')),'validation':dt.datetime(2027,2,17,12,tzinfo=ZoneInfo('America/Los_Angeles'))}[block]
if dt.datetime.now(dt.timezone.utc)<release.astimezone(dt.timezone.utc):raise SystemExit('EMBARGO: no files or network read')
import gzip,hashlib,json,math,random,urllib.parse,urllib.request
from pathlib import Path
H=Path(__file__).resolve().parent
# Source settlement schema and schedule/rule changes have not been validated.
# Fail closed until a later, documented independent review adds those checks.
raise SystemExit('BLOCKED: grader requires independent settlement-schema, schedule and rules review')
if block=='validation' and not (H/'discovery-results.json').exists():raise SystemExit('BLOCKED: discovery is incomplete')
paths=sorted((H/'manifests').glob(block+'-*.json'))
if not paths:raise SystemExit('BLOCKED: no captured games')
rows=[]
for f in paths:
 x=json.loads(f.read_text());raw=(H/x['receipt']).read_bytes()
 if hashlib.sha256(raw).hexdigest()!=x['receipt_sha256'] or hashlib.sha256((H/'PREREG.md').read_bytes()).hexdigest()!=x['prereg_sha256'] or hashlib.sha256((H/'capture.py').read_bytes()).hexdigest()!=x['code_sha256']:raise SystemExit('BLOCKED: source or frozen code hash mismatch')
 rows.extend(x['rows'])
if not rows or len({r['quotes'][1]['ticker'] for r in rows})!=len(rows):raise SystemExit('BLOCKED: empty or duplicate cohort')
settlements=[]
for x in rows:
 ticker=x['quotes'][1]['ticker'];url='https://api.elections.kalshi.com/trade-api/v2/markets/'+urllib.parse.quote(ticker,safe='')
 try:
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0'}),timeout=15) as r:body=r.read(1000000)
  m=json.loads(body)['market']
 except Exception:raise SystemExit('BLOCKED: settlement source unavailable')
 if m.get('ticker')!=ticker or m.get('status') not in ('finalized','settled') or m.get('result') not in ('yes','no'):raise SystemExit('BLOCKED: settlement not final binary')
 # Refuse to infer binary payout from a yes/no label alone when a value is absent.
 v=m.get('settlement_value');expected=100 if m['result']=='yes' else 0
 if v is None or float(v)!=expected:raise SystemExit('BLOCKED: explicit binary settlement value missing or inconsistent')
 settlements.append({'ticker':ticker,'result':m['result'],'raw':body.decode('utf-8'),'sha256':hashlib.sha256(body).hexdigest()})
randomizer=random.Random(1392026); game_ids=sorted({r['game'] for r in rows}); grouped={g:[i for i,r in enumerate(rows) if r['game']==g] for g in game_ids}; boot=[[i for g in randomizer.choices(game_ids,k=len(game_ids)) for i in grouped[g]] for _ in range(10000)]
def interval(v):
 v=sorted(v);return [v[249],v[9749]]
def summary(side):
 hits=[int((z['result']=='yes')==(side=='yes')) for z in settlements];p=[r[side+'_p'] for r in rows];a=[r[side+'_ask'] for r in rows]; fee=lambda v:.07*v*(1-v)
 cost=[v+fee(v) for v in a]; stress=[min(1,v+.01)+fee(min(1,v+.01)) for v in a];rounded=[v+math.ceil((fee(v)-1e-12)*100)/100 for v in a]
 clip=lambda v:max(.001,min(.999,v))
 ll=lambda v,y:-(y*math.log(clip(v))+(1-y)*math.log(1-clip(v)))
 net=[h-c for h,c in zip(hits,cost)];llgain=[ll(q,y)-ll(z,y) for q,z,y in zip(a,p,hits)];bgain=[(q-y)**2-(z-y)**2 for q,z,y in zip(a,p,hits)]
 mean=lambda v,ii:sum(v[i] for i in ii)/len(ii)
 roi=lambda costs,ii:sum(hits[i]-costs[i] for i in ii)/sum(costs[i] for i in ii)
 ids=list(range(len(rows))); avg=mean(net,ids); null=[mean(net,z)-avg for z in boot];pval=(1+sum(abs(v)>=abs(avg) for v in null))/(1+len(null))
 return {'n':len(rows),'hits':sum(hits),'games':len(game_ids),'mean_forecast':mean(p,ids),'mean_ask':mean(a,ids),'hit_rate':mean(hits,ids),'calibration_hit_minus_forecast':mean(hits,ids)-mean(p,ids),'calibration_hit_minus_ask':mean(hits,ids)-mean(a,ids),'forecast_ll':sum(ll(v,y) for v,y in zip(p,hits))/len(rows),'ask_ll':sum(ll(v,y) for v,y in zip(a,hits))/len(rows),'ll_gain_ask_minus_forecast':mean(llgain,ids),'ll_gain_ci':interval([mean(llgain,z) for z in boot]),'brier_gain_ask_minus_forecast':mean(bgain,ids),'brier_gain_ci':interval([mean(bgain,z) for z in boot]),'mean_net':avg,'mean_net_ci':interval([mean(net,z) for z in boot]),'roi':roi(cost,ids),'roi_ci':interval([roi(cost,z) for z in boot]),'roi_plus_cent':roi(stress,ids),'roi_rounded_fee':roi(rounded,ids),'p_two_sided_centered_bootstrap':pval}
sides={s:summary(s) for s in ('yes','no')};order=sorted(sides,key=lambda s:sides[s]['p_two_sided_centered_bootstrap']);ps=[sides[s]['p_two_sided_centered_bootstrap'] for s in order]
for i,s in enumerate(order):
 sides[s]['bh_q']=min(1,min(ps[j]*2/(j+1) for j in range(i,2)))
 sides[s]['by_q']=min(1,min(ps[j]*3/(j+1) for j in range(i,2)))
out={'block':block,'graded_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'games':len(game_ids),'tests_run':2,'sides':sides,'notice':'Descriptive statistics only: this preregistration omitted a numeric promotion gate; a separate preregistered validation gate is required. Verify source semantics and actual book age independently.'}
with gzip.open(H/f'{block}-settlements.json.gz','xt') as f:json.dump(settlements,f)
with (H/f'{block}-results.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps({'games':len(game_ids),'rows':len(rows),'tests_run':2}))
