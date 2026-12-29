#!/usr/bin/env python3
"""One complete public-GET-only pregame schedule and two listing snapshots."""
import base64, datetime as dt, gzip, hashlib, json, sys, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent
NOW=lambda:dt.datetime.now(dt.timezone.utc).isoformat()

def get(url):
    rec={'url':url,'start_utc':NOW()}
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=15) as r:
            body=r.read(8_000_001); rec['status']=r.status
        if len(body)>8_000_000: raise ValueError('response too large')
        rec['body_sha256']=hashlib.sha256(body).hexdigest()
        rec['body_base64']=base64.b64encode(body).decode('ascii')
        json.loads(body)
    except Exception as e: rec['error']=type(e).__name__+': '+str(e)[:180]
    rec['end_utc']=NOW()
    return rec

def body(rec): return json.loads(base64.b64decode(rec['body_base64']))

def market_pass():
    records=[]; errors=[]; cursor=''; seen=set()
    for _ in range(10):
        args={'series_ticker':'KXNBAGAME','status':'open','with_nested_markets':'true','limit':200}
        if cursor: args['cursor']=cursor
        rec=get('https://api.elections.kalshi.com/trade-api/v2/events?'+urllib.parse.urlencode(args)); records.append(rec)
        if 'error' in rec or not isinstance(body(rec).get('events'),list): errors.append('page failure'); break
        cursor=body(rec).get('cursor') or ''
        if not cursor: return records,errors
        if cursor in seen: errors.append('repeated cursor'); break
        seen.add(cursor)
    errors.append('incomplete pagination')
    return records,errors

def main():
    if len(sys.argv)!=2: raise SystemExit('usage: capture.py YYYY-MM-DD in Pacific')
    day=dt.date.fromisoformat(sys.argv[1]); today=dt.datetime.now(ZoneInfo('America/Los_Angeles')).date()
    if day!=today or not dt.date(2026,12,1)<=day<=dt.date(2026,12,28): raise SystemExit('only current local discovery/validation date')
    path=H/('capture_'+day.isoformat()+'.json.gz')
    if path.exists(): raise SystemExit('refusing to overwrite')
    schedule=get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates='+day.strftime('%Y%m%d')+'&limit=1000')
    errors=[]
    if 'error' in schedule or not isinstance(body(schedule).get('events'),list): errors.append('schedule failure')
    first,e1=market_pass(); errors+=e1
    first_done=NOW(); marker=time.monotonic()
    while time.monotonic()-marker<60: time.sleep(max(0,min(1,60-(time.monotonic()-marker))))
    second,e2=market_pass(); errors+=e2
    out={'date_pt':day.isoformat(),'schedule':schedule,'first':first,'second':second,'first_completed_utc':first_done,
         'second_started_utc':second[0]['start_utc'],'completed_utc':NOW(),'errors':errors,
         'prereg_sha256':hashlib.sha256((H/'PREREG.md').read_bytes()).hexdigest()}
    raw=json.dumps(out,sort_keys=True,separators=(',',':')).encode()
    with path.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z: z.write(raw)
    print(json.dumps({'path':path.name,'errors':errors,'bytes':path.stat().st_size,'completed_utc':out['completed_utc']}))
if __name__=='__main__': main()
