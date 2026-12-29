#!/usr/bin/env python3
"""Paper-only public GET capture, one prior-evening attempt for Dec 1."""
import base64, datetime as dt, gzip, hashlib, json, os, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
PT=ZoneInfo('America/Los_Angeles')
BASE='https://api.elections.kalshi.com/trade-api/v2/'
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def get(url):
    r={'url':url,'start_utc':now(),'start_mono_ns':time.monotonic_ns()}
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'nba-human-research/1.0','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=20) as resp:
            r['status']=resp.status; raw=resp.read(8*1024*1024+1)
        if len(raw)>8*1024*1024: raise ValueError('response exceeds 8 MiB')
        r['body_b64']=base64.b64encode(raw).decode(); r['sha256']=hashlib.sha256(raw).hexdigest()
        r['_parsed']=json.loads(raw)
    except Exception as e: r['error']=f'{type(e).__name__}: {e}'[:300]
    r['end_utc']=now();r['end_mono_ns']=time.monotonic_ns()
    return r

def main():
    wall=dt.datetime.now(PT); target=dt.date(2026,12,1)
    if wall.date()!=target-dt.timedelta(days=1) or not(dt.time(18)<=wall.time()<dt.time(23,59,59,999999)):
        raise SystemExit('outside registered window')
    with (P/'capture.claimed.json').open('x') as f:
        json.dump({'at':wall.isoformat(),'target':str(target)},f); f.flush();os.fsync(f.fileno())
    receipts=[]; errors=[]; tickers=[]; pagination=False
    for offset in range(3,-1,-1):
        date=target-dt.timedelta(days=offset)
        url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?'+urllib.parse.urlencode({'dates':date.strftime('%Y%m%d'),'limit':1000})
        r=get(url); receipts.append(r)
        if r.get('status')!=200 or not isinstance(r.get('_parsed',{}).get('events'),list):errors.append('schedule '+str(date))
    cursor='';seen=set()
    for i in range(20):
        q={'series_ticker':'KXNBAGAME','status':'open','with_nested_markets':'true','limit':200}
        if cursor:q['cursor']=cursor
        r=get(BASE+'events?'+urllib.parse.urlencode(q));receipts.append(r)
        body=r.get('_parsed',{})
        if r.get('status')!=200 or not isinstance(body.get('events'),list):errors.append('event request failed');break
        for event in body['events']:
            # Date from exact venue event ticker; downstream independently maps ESPN game and contract.
            if '26DEC01' in event.get('event_ticker',''):
                tickers.extend(m.get('ticker') for m in event.get('markets',[]) if m.get('ticker'))
        cursor=body.get('cursor') or ''
        if not cursor:pagination=True;break
        if cursor in seen:errors.append('repeated cursor');break
        seen.add(cursor)
    if not pagination:errors.append('incomplete pagination')
    for ticker in sorted(set(tickers)):
        r=get(BASE+'markets/'+urllib.parse.quote(ticker,safe='')+'/orderbook?depth=1');receipts.append(r)
        if r.get('status')!=200:errors.append('book '+ticker)
    for r in receipts:r.pop('_parsed',None)
    obj={'claimed_at':wall.isoformat(),'target':str(target),'protocol_sha256':hashlib.sha256((P/'PREREG.md').read_bytes()).hexdigest(),'collector_sha256':hashlib.sha256((P/'capture.py').read_bytes()).hexdigest(),'pagination_complete':pagination,'books_requested':len(set(tickers)),'errors':errors,'receipts':receipts}
    raw=json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
    with (P/'receipt.json.gz').open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(raw)
    print(json.dumps({'requests':len(receipts),'books_requested':len(set(tickers)),'pagination_complete':pagination,'errors':errors,'bytes':(P/'receipt.json.gz').stat().st_size,'receipt_sha256':hashlib.sha256((P/'receipt.json.gz').read_bytes()).hexdigest()}))
if __name__=='__main__':main()
