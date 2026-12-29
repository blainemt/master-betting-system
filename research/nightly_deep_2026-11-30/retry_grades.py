import gzip,json,time,collections,requests
from pathlib import Path
from datetime import datetime,timezone
O=Path(__file__).resolve().parent; f=O/'paper_nov29_grades.json.gz'; d=json.load(gzip.open(f,'rt')); p=O.parents[1]/'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz'; rows=json.load(gzip.open(p,'rt'))['candidates_included']; markets=d['markets']; missing=sorted({r['ticker'] for r in rows}-markets.keys()); errors=[]; s=requests.Session()
for i in range(0,len(missing),25):
 batch=missing[i:i+25]
 for trial in range(3):
  try:
   x=s.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(batch),'limit':1000},timeout=20);x.raise_for_status()
   for a in x.json().get('markets',[]):
    if a.get('ticker') in batch:markets[a['ticker']]={k:a.get(k) for k in ('ticker','status','result','settlement_value','expiration_value','settlement_ts','close_time','expiration_time','last_updated_time')}
   break
  except requests.RequestException as e:
   if trial==2:errors.append({'batch':i,'error':str(e)[:80]})
   time.sleep(1+trial)
 time.sleep(.35)
counts=collections.Counter();graded=[]
for r in rows:
 x=markets.get(r['ticker']);status=x.get('status') if x else None;result=x.get('result') if x else None
 grade='unknown' if x is None else 'pending' if status not in ('finalized','settled') else 'void' if result not in ('yes','no') else 'win' if result==r['side'] else 'loss';counts[grade]+=1
 if grade in ('win','loss'):graded.append({k:r.get(k) for k in ('ticker','side','league','market','ask','model_p','source_fetched_at','start_utc')}|{'game':r['event_id'],'grade':grade})
d.update(captured_utc=datetime.now(timezone.utc).isoformat(),returned_tickers=len(markets),counts=dict(counts),errors=errors,markets=markets,graded=graded)
f.write_bytes(gzip.compress(json.dumps(d,sort_keys=True,separators=(',',':')).encode(),mtime=0));print(json.dumps({k:v for k,v in d.items() if k not in ('markets','graded')},indent=2))
