#!/usr/bin/env python3
"""Paper-only grader: embargo enforced before any target outcome request."""
import base64,datetime as dt,gzip,hashlib,json,math,random,time,urllib.parse,urllib.request
from pathlib import Path
P=Path(__file__).resolve().parent
SOURCE=P.parent/'round_140'
BASE='https://api.elections.kalshi.com/trade-api/v2/markets/'
def ts(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def fee(p):return .07*p*(1-p)
def ll(p,y):return -(y*math.log(p)+(1-y)*math.log(1-p))
def pct(v,q):
 a=sorted(v);x=(len(a)-1)*q;i=int(x);return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(x-i)
def ci(clusters,fn,seed):
 if len(clusters)<2:return None
 rng=random.Random(seed);vals=[];n=len(clusters)
 for _ in range(10000):
  sample=[x for i in range(n) for x in clusters[rng.randrange(n)]]
  v=fn(sample)
  if v is not None:vals.append(v)
 return [pct(vals,.025),pct(vals,.975)] if vals else None
def roi(r):
 den=sum(x[1]+fee(x[1]) for x in r)
 return sum(x[0]-x[1]-fee(x[1]) for x in r)/den if den else None
def adjust(ps,by=False):
 n=len(ps);harm=sum(1/i for i in range(1,n+1)) if by else 1;idx=sorted(range(n),key=lambda i:ps[i]);out=[1.]*n;cur=1.
 for j in range(n-1,-1,-1):
  cur=min(cur,ps[idx[j]]*n*harm/(j+1));out[idx[j]]=min(1.,cur)
 return out
def sign_test(values,dates,seed):
 if len(values)<30 or dates<10 or max(values,default=0)==min(values,default=0):return 1.
 rng=random.Random(seed);observed=abs(sum(values));extreme=0
 for _ in range(20000):
  if abs(sum(v*(1 if rng.random()<.5 else -1) for v in values))>=observed-1e-12:extreme+=1
 return (extreme+1)/20001

def summarize(rows):
 slots=[]
 for f in 'ABC':
  subset=[r for r in rows if r['flags'][f] and r.get('y') in (0,1)]
  for side in ('YES','NO'):
   z=[(r['y'] if side=='YES' else 1-r['y'],r['market']['yes_ask'] if side=='YES' else r['market']['no_ask']) for r in subset];stress=[(y,p+.01) for y,p in z if p+.01<1];profits=[y-p-fee(p) for y,p in z]
   dates=len({r['date'] for r in subset}); gameci=ci([[x] for x in z],roi,14002); stressci=ci([[x] for x in stress],roi,14002)
   date_groups=[[x for x,r in zip(z,subset) if r['date']==d] for d in sorted({r['date'] for r in subset})]; stress_dates=[[x for x,r in zip(z,subset) if r['date']==d and x[1]+.01<1] for d in sorted({r['date'] for r in subset})];stress_dates=[[(y,p+.01) for y,p in group] for group in stress_dates]; costgap=lambda sample:sum(y-p-fee(p) for y,p in sample)/len(sample) if sample else None
   slots.append({'hit_minus_cost_game_ci':ci([[x] for x in z],costgap,14002),'hit_minus_cost_date_ci':ci(date_groups,costgap,14002),'stress_date_ci':ci(stress_dates,roi,14002),'name':f+'-'+side,'n':len(z),'dates':dates,'mean_ask':sum(p for y,p in z)/len(z) if z else None,'hit_rate':sum(y for y,p in z)/len(z) if z else None,'hit_minus_ask':sum(y-p for y,p in z)/len(z) if z else None,'roi':roi(z),'roi_game_ci':gameci,'roi_date_ci':None if dates<2 else ci([[x for x,r in zip(z,subset) if r['date']==d] for d in sorted({r['date'] for r in subset})],roi,14002),'stress_roi':roi(stress),'stress_game_ci':stressci,'stress_excluded':len(z)-len(stress),'p':sign_test(profits,dates,14001)})
  for sign in ('minus','plus'):
   gains=[ll(r['market']['yes_ask'],r['y'])-ll(r['forecast_'+sign],r['y']) for r in subset]; dates=len({r['date'] for r in subset}); n=len(subset)
   def avg(x):return sum(x)/len(x) if x else None
   date_gains=[[gain for gain,r in zip(gains,subset) if r['date']==d] for d in sorted({r['date'] for r in subset})]
   slots.append({'ll_gain_date_ci':ci(date_gains,avg,14002),'name':f+'-model-'+sign,'n':n,'dates':dates,'ask_logloss':avg([ll(r['market']['yes_ask'],r['y']) for r in subset]),'model_logloss':avg([ll(r['forecast_'+sign],r['y']) for r in subset]),'mid_logloss':avg([ll(r['midpoint'],r['y']) for r in subset]),'ask_brier':avg([(r['market']['yes_ask']-r['y'])**2 for r in subset]),'model_brier':avg([(r['forecast_'+sign]-r['y'])**2 for r in subset]),'mid_brier':avg([(r['midpoint']-r['y'])**2 for r in subset]),'model_calibration':avg([r['y']-r['forecast_'+sign] for r in subset]),'ask_calibration':avg([r['y']-r['market']['yes_ask'] for r in subset]),'ll_gain_game_ci':ci([[v] for v in gains],avg,14002),'p':sign_test(gains,dates,14001)})
 ps=[s['p'] for s in slots]
 for s,bh,by in zip(slots,adjust(ps),adjust(ps,True)):s.update(bh_q=bh,by_q=by)
 return slots

def get(url):
 result={'url':url,'start_utc':dt.datetime.now(dt.timezone.utc).isoformat()}
 try:
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'nba-workload-paper/1.0'}),timeout=20) as r:result['status']=r.status;raw=r.read(8*1024*1024+1)
  if len(raw)>8*1024*1024:raise ValueError('response too large')
  result['sha256']=hashlib.sha256(raw).hexdigest();result['body_b64']=base64.b64encode(raw).decode();result['_body']=json.loads(raw)
 except Exception as e:result['error']=f'{type(e).__name__}: {e}'[:300]
 result['end_utc']=dt.datetime.now(dt.timezone.utc).isoformat();return result

def main():
 cohort=json.loads((SOURCE/'cohort.json').read_text());data=json.loads(gzip.decompress((SOURCE/'receipt.json.gz').read_bytes()))
 schedule=next(json.loads(base64.b64decode(r['body_b64'])) for r in data['receipts'] if 'scoreboard?' in r['url'] and '20261201' in r['url'])
 gate=max(ts(e['date']) for e in schedule['events'])+dt.timedelta(hours=8)
 if dt.datetime.now(dt.timezone.utc)<gate:raise SystemExit('EMBARGO: target outcomes not queried before '+gate.isoformat())
 receipts=[];rows=[]
 for row in cohort['rows']:
  market=get(BASE+urllib.parse.quote(row['market']['ticker'],safe=''));receipts.append(market)
  espn=get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?'+urllib.parse.urlencode({'event':row['game_id']}));receipts.append(espn)
  m=market.get('_body',{}).get('market',{});header=espn.get('_body',{}).get('header',{});status=header.get('competitions',[{}])[0].get('status',{}).get('type',{})
  binary=m.get('status') in ('finalized','settled') and m.get('result') in ('yes','no') and status.get('completed') is True
  rows.append({**row,'date':'2026-12-01','y':int(m['result']=='yes') if binary else None,'market_status':m.get('status'),'market_result':m.get('result'),'espn_completed':status.get('completed')})
 for r in receipts:r.pop('_body',None)
 output={'gate_utc':gate.isoformat(),'graded_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'n_frozen':len(rows),'n_binary':sum(r['y'] is not None for r in rows),'missing_or_nonbinary':sum(r['y'] is None for r in rows),'family_size':12,'slots':summarize(rows),'rows':rows,'receipts':receipts,'note':'Conditional binary results; portfolio including voids and unsettled rows is not calculated. All estimates are paper-only. Review game settlement, source and fee rounding independently.'}
 path=P/('grade_'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.json.gz')
 with path.open('xb') as f:
  with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(json.dumps(output,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
 print(json.dumps({'artifact':str(path),'n_binary':output['n_binary'],'n_frozen':len(rows)}))
if __name__=='__main__':main()
