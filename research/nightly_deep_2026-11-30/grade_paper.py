#!/usr/bin/env python3
"""Read frozen paper candidates and public Kalshi market status, save only in this directory."""
import json,gzip,time,sys,hashlib,collections
from pathlib import Path
from datetime import datetime,timezone
import requests
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
p=R/'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz';blob=json.load(gzip.open(p,'rt'));rows=blob['candidates_included'];tickers=sorted({r['ticker'] for r in rows});out={};errors=[];sess=requests.Session()
for i in range(0,len(tickers),100):
 batch=tickers[i:i+100]
 try:
  resp=sess.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(batch),'limit':1000},timeout=20);resp.raise_for_status()
  for x in resp.json().get('markets',[]):
   if x.get('ticker') in batch:out[x['ticker']]={k:x.get(k) for k in ('ticker','status','result','settlement_value','expiration_value','settlement_ts','close_time','expiration_time','last_updated_time')}
 except Exception as ex:errors.append({'batch_start':i,'exception':type(ex).__name__})
 time.sleep(.3)
counts=collections.Counter();graded=[]
for r in rows:
 x=out.get(r['ticker']);status=x.get('status') if x else None;result=x.get('result') if x else None
 grade='unknown' if x is None else 'pending' if status not in ('finalized','settled') else 'void' if result not in ('yes','no') else 'win' if result==r['side'] else 'loss';counts[grade]+=1
 if grade in ('win','loss'):graded.append({'ticker':r['ticker'],'side':r['side'],'league':r['league'],'market':r['market'],'ask':r['ask'],'model_p':r['model_p'],'grade':grade,'game':r['event_id'],'source_fetched_at':r.get('source_fetched_at'),'start_utc':r.get('start_utc')})
obj={'captured_utc':datetime.now(timezone.utc).isoformat(),'candidate_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'candidate_frozen_at_pt':blob.get('frozen_at_pt'),'candidate_rows':len(rows),'requested_tickers':len(tickers),'returned_tickers':len(out),'counts':dict(counts),'errors':errors,'markets':out,'graded':graded}
(O/'paper_nov29_grades.json.gz').write_bytes(gzip.compress(json.dumps(obj,sort_keys=True,separators=(',',':')).encode(),mtime=0));print(json.dumps({k:v for k,v in obj.items() if k not in ('markets','graded')},indent=2))
