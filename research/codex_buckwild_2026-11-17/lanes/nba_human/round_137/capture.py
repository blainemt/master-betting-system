#!/usr/bin/env python3
"""One-shot public GET-only NBA ladder metadata capture; no order endpoint."""
import datetime as dt, gzip, hashlib, json, os, sys, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
PT=ZoneInfo('America/Los_Angeles')
SERIES=('KXNBASPREAD','KXNBATOTAL','KXNBAPTS')
BASE='https://api.elections.kalshi.com/trade-api/v2/'

def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def get(url):
    result={'url':url,'start_utc':now(),'start_mono_ns':time.monotonic_ns()}
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'paper-ladder-research/1.0','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=20) as response:
            result['status']=response.status; raw=response.read(12*1024*1024+1)
        if len(raw)>12*1024*1024: raise ValueError('response exceeds 12 MiB')
        result['sha256']=hashlib.sha256(raw).hexdigest(); result['body']=json.loads(raw)
    except Exception as e: result['error']=f'{type(e).__name__}: {e}'[:300]
    result['end_mono_ns']=time.monotonic_ns();result['end_utc']=now()
    return result

def main():
    wall=dt.datetime.now(PT); target=wall.date()+dt.timedelta(days=1)
    if not (dt.date(2026,12,1)<=target<=dt.date(2026,12,7) and dt.time(18)<=wall.time()<dt.time(23,59,59,999999)):
        raise SystemExit('outside preregistered prior-evening validation slot')
    marker=P/f'{target}.claimed.json'
    with marker.open('x') as f: json.dump({'claimed_at':wall.isoformat(),'target':str(target)},f); f.flush();os.fsync(f.fileno())
    receipts=[]; complete={}; errors=[]
    schedule='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?'+urllib.parse.urlencode({'dates':target.strftime('%Y%m%d'),'limit':1000})
    rr=get(schedule);receipts.append(rr)
    if rr.get('status')!=200 or 'events' not in rr.get('body',{}):errors.append('schedule request failed')
    for series in SERIES:
        cursor='';seen=set();done=False
        for _ in range(20):
            q={'series_ticker':series,'status':'open','with_nested_markets':'true','limit':200}
            if cursor:q['cursor']=cursor
            rr=get(BASE+'events?'+urllib.parse.urlencode(q));receipts.append(rr)
            body=rr.get('body',{})
            if rr.get('status')!=200 or not isinstance(body.get('events'),list): errors.append(series+' failed');break
            cursor=body.get('cursor') or ''
            if not cursor:done=True;break
            if cursor in seen:errors.append(series+' cursor repeated');break
            seen.add(cursor)
        complete[series]=done
        if not done and series+' failed' not in errors:errors.append(series+' pagination incomplete')
    artifact={'target_date':str(target),'claimed_at':wall.isoformat(),'protocol_sha256':hashlib.sha256((P/'PREREG.md').read_bytes()).hexdigest(),'collector_sha256':hashlib.sha256((P/'capture.py').read_bytes()).hexdigest(),'receipts':receipts,'pagination_complete':complete,'errors':errors}
    data=json.dumps(artifact,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    outfile=P/f'{target}.metadata.json.gz'
    with outfile.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(data)
    print(json.dumps({'target':str(target),'pagination_complete':complete,'errors':errors,'requests':len(receipts),'compressed_bytes':outfile.stat().st_size,'sha256':hashlib.sha256(outfile.read_bytes()).hexdigest()}))
if __name__=='__main__':main()
