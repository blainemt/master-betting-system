#!/usr/bin/env python3
import base64, datetime as dt, gzip, hashlib, json, os, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
PT=ZoneInfo('America/Los_Angeles')
BASE='https://api.elections.kalshi.com/trade-api/v2/'
def get(url):
    r={'url':url,'start_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'start_mono_ns':time.monotonic_ns()}
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'nba-workload-paper/1.0','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=12) as response:
            r['status']=response.status; raw=response.read(8*1024*1024+1)
        if len(raw)>8*1024*1024:raise ValueError('response too large')
        r['sha256']=hashlib.sha256(raw).hexdigest();r['body_b64']=base64.b64encode(raw).decode();r['_body']=json.loads(raw)
    except Exception as e:r['error']=f'{type(e).__name__}: {e}'[:250]
    r['end_utc']=dt.datetime.now(dt.timezone.utc).isoformat();r['end_mono_ns']=time.monotonic_ns()
    return r
def main():
    wall=dt.datetime.now(PT)
    if wall.date()!=dt.date(2026,12,1) or not dt.time(3)<=wall.time()<dt.time(5):raise SystemExit('outside preregistered capture window')
    with (P/'capture.claimed.json').open('x') as f:json.dump({'claimed_at':wall.isoformat()},f);f.flush();os.fsync(f.fileno())
    receipts=[]; errors=[];events=[];tickers=[]
    for day in range(28,32):
        date=dt.date(2026,11,day) if day<=30 else dt.date(2026,12,1)
        rr=get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?'+urllib.parse.urlencode({'dates':date.strftime('%Y%m%d'),'limit':1000}));receipts.append(rr)
        if rr.get('status')!=200 or not isinstance(rr.get('_body',{}).get('events'),list):errors.append('schedule '+str(date));continue
        if day<=30:events.extend(rr['_body']['events'])
    for event in events:
        eid=event.get('id')
        if eid:
            rr=get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?'+urllib.parse.urlencode({'event':eid}));receipts.append(rr)
            if rr.get('status')!=200:errors.append('summary '+str(eid))
    cursor='';seen=set();complete=False
    for i in range(30):
        q={'series_ticker':'KXNBATOTAL','status':'open','with_nested_markets':'true','limit':200}
        if cursor:q['cursor']=cursor
        rr=get(BASE+'events?'+urllib.parse.urlencode(q));receipts.append(rr);body=rr.get('_body',{})
        if rr.get('status')!=200 or not isinstance(body.get('events'),list):errors.append('metadata request');break
        for event in body['events']:
            if '26DEC01' in event.get('event_ticker',''):tickers.extend(m.get('ticker') for m in event.get('markets',[]) if m.get('ticker'))
        cursor=body.get('cursor') or ''
        if not cursor:complete=True;break
        if cursor in seen:errors.append('repeated cursor');break
        seen.add(cursor)
    for ticker in sorted(set(tickers)):
        rr=get(BASE+'markets/'+urllib.parse.quote(ticker,safe='')+'/orderbook?depth=1');receipts.append(rr)
        if rr.get('status')!=200:errors.append('book '+ticker)
    for r in receipts:r.pop('_body',None)
    artifact={'claimed_at':wall.isoformat(),'target':'2026-12-01','protocol_sha256':hashlib.sha256((P/'PREREG.md').read_bytes()).hexdigest(),'collector_sha256':hashlib.sha256((P/'capture.py').read_bytes()).hexdigest(),'pagination_complete':complete,'books_requested':len(set(tickers)),'errors':errors,'receipts':receipts}
    raw=json.dumps(artifact,sort_keys=True,separators=(',',':')).encode()
    with (P/'receipt.json.gz').open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(raw)
    print(json.dumps({'requests':len(receipts),'books_requested':len(set(tickers)),'complete':complete,'errors':errors,'size':(P/'receipt.json.gz').stat().st_size,'sha256':hashlib.sha256((P/'receipt.json.gz').read_bytes()).hexdigest()}))
if __name__=='__main__':main()
