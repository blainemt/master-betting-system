#!/usr/bin/env python3
"""Single-use, GET-only prospective CBB capture. Never fetches settlement."""
import base64, datetime as dt, gzip, hashlib, json, os, re, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
UTC=dt.timezone.utc; PT=ZoneInfo('America/Los_Angeles')
BASE='https://api.elections.kalshi.com/trade-api/v2/'
SERIES=('KXNCAAMBTOTAL',)
def now(): return dt.datetime.now(UTC).isoformat()
def get(url):
    row={'url':url,'start_utc':now(),'start_mono_ns':time.monotonic_ns()}
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'paper-cbb-nested-screen/1.0','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=25) as r:
            raw=r.read(12*1024*1024+1); row['status']=r.status
        if len(raw)>12*1024*1024: raise ValueError('response too large')
        row['sha256']=hashlib.sha256(raw).hexdigest();row['raw_base64']=base64.b64encode(raw).decode('ascii')
        body=json.loads(raw)
    except Exception as e:
        row['error']=f'{type(e).__name__}: {e}'[:200];body={}
    row['end_utc']=now();row['end_mono_ns']=time.monotonic_ns()
    return row,body

def main():
    wall=dt.datetime.now(PT)
    if wall.date()!=dt.date(2026,12,1) or wall.hour>=9: raise SystemExit('outside preregistered capture date')
    marker=P/'capture_v3.claim.json'
    with marker.open('x') as f: json.dump({'started_pt':wall.isoformat()},f);f.flush();os.fsync(f.fileno())
    receipts=[];errors=[]; events=[];complete={}
    url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':'20261201','limit':1000,'groups':50})
    r,schedule=get(url);receipts.append(r)
    if not isinstance(schedule.get('events'),list):errors.append('schedule unavailable')
    for series in SERIES:
        cursor='';seen=set();done=False
        for _ in range(30):
            q={'series_ticker':series,'status':'open','with_nested_markets':'true','limit':200}
            if cursor:q['cursor']=cursor
            r,body=get(BASE+'events?'+urllib.parse.urlencode(q));receipts.append(r)
            if not isinstance(body.get('events'),list):errors.append(series+' metadata unavailable');break
            events.extend(body['events']);cursor=body.get('cursor') or ''
            if not cursor:done=True;break
            if cursor in seen:errors.append(series+' cursor repeated');break
            seen.add(cursor)
        complete[series]=done
        if not done:errors.append(series+' incomplete')
    # Retrieve all Dec 1 candidate ticker books, with no price or outcome filtering.
    # If this is too large, stop; an incomplete universe is not a valid sample.
    tickers=set()
    for ev in events:
        series=ev.get('series_ticker');et=ev.get('event_ticker','')
        if series not in SERIES or not et.startswith(series+'-26DEC01'):continue
        for m in ev.get('markets',[]):
            if m.get('status') in ('active','open') and m.get('ticker'):tickers.add(m['ticker'])
    tickers=sorted(tickers)
    if len(tickers)>4000:errors.append('too many target books; none requested');tickers=[]
    for i in range(0,len(tickers),40):
        url=BASE+'markets/orderbooks?'+urllib.parse.urlencode([('tickers',t) for t in tickers[i:i+40]])
        r,b=get(url);receipts.append(r)
        if not isinstance(b.get('orderbooks'),list):errors.append('book batch '+str(i//40)+' unavailable')
    output={'date':'2026-12-01','protocol_sha256':hashlib.sha256((P/'PREREG_V3.md').read_bytes()).hexdigest(),'script_sha256':hashlib.sha256((P/'capture_v3.py').read_bytes()).hexdigest(),'complete':complete,'errors':errors,'book_tickers_requested':len(tickers),'receipts':receipts,'outcomes_accessed':False}
    raw=json.dumps(output,sort_keys=True,separators=(',',':')).encode()
    dest=P/'capture_v3_2026-12-01.json.gz'
    with dest.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(raw)
    print(json.dumps({'complete':complete,'errors':errors,'requests':len(receipts),'book_tickers_requested':len(tickers),'bytes':dest.stat().st_size,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}))
if __name__=='__main__':main()
