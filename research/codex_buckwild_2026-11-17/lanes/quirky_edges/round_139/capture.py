#!/usr/bin/env python3
"""One-shot, paper-only public GET receipt; never calls trading endpoints."""
import base64, datetime as dt, gzip, hashlib, json, os, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
UTC=dt.timezone.utc
TARGET=dt.date(2026,12,1)
def sha(b): return hashlib.sha256(b).hexdigest()
def now(): return dt.datetime.now(UTC).isoformat()
def get(url):
    v={'url':url,'start_utc':now(),'start_mono_ns':time.monotonic_ns()}
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'paper-quirk-research/1.0','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=20) as r:
            v['status']=r.status; raw=r.read(12000001)
        if len(raw)>12000000: raise ValueError('response too large')
        v['body_b64']=base64.b64encode(raw).decode();v['sha256']=sha(raw)
        data=json.loads(raw)
    except Exception as exc:
        v['error']=type(exc).__name__+': '+str(exc)[:140];data={}
    v['end_utc']=now();v['end_mono_ns']=time.monotonic_ns()
    return v,data

def main():
    local=dt.datetime.now(ZoneInfo('America/Los_Angeles'))
    if local.date()!=TARGET: raise SystemExit('outside Dec 1 PT collection date')
    claim=P/'capture.claimed.json'
    with claim.open('x') as f:
        json.dump({'utc':now(),'date':TARGET.isoformat()},f);f.flush();os.fsync(f.fileno())
    receipts=[];errors=[];events=[]
    def read(url):
        r,d=get(url);receipts.append(r)
        if r.get('status')!=200:errors.append({'url':url,'error':r.get('error','HTTP '+str(r.get('status')))})
        return d
    url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?'+urllib.parse.urlencode({'dates':'20261201','limit':1000})
    schedule=read(url)
    teams=[]
    for e in schedule.get('events',[]):
        for c in e.get('competitions',[]):
            sides=c.get('competitors',[])
            if any(x.get('homeAway')=='home' and x.get('team',{}).get('abbreviation') in {'UTA','BKN','MIL','DEN','HOU','IND','ORL','DET'} for x in sides):
                teams += [x['team']['id'] for x in sides if x.get('homeAway')=='away' and x.get('team',{}).get('id')]
    for team in sorted(set(teams)):
        read('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/'+urllib.parse.quote(team,safe='')+'/roster')
    cursor='';seen=set();complete=False
    for _ in range(30):
        q={'series_ticker':'KXNBAASSIST','status':'open','with_nested_markets':'true','limit':200}
        if cursor:q['cursor']=cursor
        d=read('https://api.elections.kalshi.com/trade-api/v2/events?'+urllib.parse.urlencode(q))
        if not isinstance(d.get('events'),list):errors.append({'stage':'event response invalid'});break
        events+=d['events'];cursor=d.get('cursor') or ''
        if not cursor:complete=True;break
        if cursor in seen:errors.append({'stage':'repeated cursor'});break
        seen.add(cursor)
    if not complete:errors.append({'stage':'pagination incomplete'})
    # Request books for all target-date candidate markets; selector will enforce all preregistered guards.
    tickers=sorted({m['ticker'] for e in events if '26DEC01' in e.get('event_ticker','') for m in e.get('markets',[]) if m.get('ticker')})
    for ticker in tickers:
        read('https://api.elections.kalshi.com/trade-api/v2/markets/'+urllib.parse.quote(ticker,safe='')+'/orderbook?depth=1')
    obj={'target':TARGET.isoformat(),'prereg_sha256':sha((P/'PREREG.md').read_bytes()),'code_sha256':sha((P/'capture.py').read_bytes()),'pagination_complete':complete,'books_requested':len(tickers),'errors':errors,'receipts':receipts}
    raw=json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode();path=P/'receipt.json.gz'
    with path.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(raw)
    print(json.dumps({'requests':len(receipts),'books_requested':len(tickers),'pagination_complete':complete,'errors':errors,'receipt_sha256':sha(path.read_bytes()),'bytes':path.stat().st_size}))
if __name__=='__main__':main()
