#!/usr/bin/env python3
"""GET-only multi-slate CBB paper study; never reads settlement."""
import argparse,datetime as dt,gzip,hashlib,json,os,time,urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
import selector as s
H=Path(__file__).resolve().parent
PT=ZoneInfo('America/Los_Angeles')
FIRST=dt.date(2026,11,26); LAST=dt.date(2026,12,9); PILOT=dt.date(2026,11,25)

def slot(now):
    if now.tzinfo is None: raise ValueError('timezone required')
    now=now.astimezone(PT); d=now.date()
    if not FIRST<=d<=LAST: return 'outside'
    if now.time()<dt.time(5,30): return 'early'
    if now.time()>=dt.time(5,45): return 'missed'
    return 'capture'

def write_once(path,obj):
    data=(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())

def fetch(target):
    reads=[];inventories={};errors=[];counts={};selected=[]
    try:
        url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':target.strftime('%Y%m%d'),'limit':1000,'groups':50})
        r=s.get(url);reads.append(r); schedules=s.body(r)['events']
        if not isinstance(schedules,list):raise ValueError('schedule events missing')
        for series in s.SERIES:
            events=[];cursor='';seen=set();done=False
            for _ in range(10):
                q={'series_ticker':series,'status':'open','with_nested_markets':'true','limit':200}
                if cursor:q['cursor']=cursor
                r=s.get(s.BASE+'events?'+urllib.parse.urlencode(q));reads.append(r);data=s.body(r)
                if not isinstance(data.get('events'),list):raise ValueError('events missing')
                events.extend(data['events']);cursor=data.get('cursor') or ''
                if not cursor:done=True;break
                if cursor in seen:raise ValueError('cursor repeated')
                seen.add(cursor)
            if not done:raise ValueError('pagination incomplete')
            inventories[series]=events
        end=dt.datetime.fromisoformat(reads[-1]['end'])
        selected,counts=s.select(schedules,inventories[s.SERIES[0]],inventories[s.SERIES[1]],end,target)
    except Exception as e:
        errors.append(f'{type(e).__name__}: {e}'[:300])
        selected=[];counts={}
    receipt={'reads':reads,'target_date':str(target),'protocol_sha256':s.sha((H/'PREREG.md').read_bytes()),'collector_sha256':s.sha((H/'collector.py').read_bytes()),'selector_sha256':s.sha((H/'selector.py').read_bytes())}
    return receipt,{'target_date':str(target),'counts':counts,'selected':selected,'errors':errors,'verdict':'COVERAGE_FAILURE' if errors or not selected else 'NEEDS_FORWARD_DATA'}

def capture(target,pilot=False):
    target=dt.date.fromisoformat(str(target)); now=dt.datetime.now(PT)
    if pilot:
        if target!=PILOT or now.date()>PILOT or now>=dt.datetime.combine(PILOT,dt.time(5,30),PT):raise ValueError('pilot window closed')
        tag='pilot'
    else:
        if target!=now.date() or slot(now)!='capture':raise ValueError('outside registered slot')
        tag=str(target)
    marker=H/(tag+'.claimed.json')
    write_once(marker,{'claimed_at':now.isoformat(),'target':str(target),'pilot':pilot})
    receipt,summary=fetch(target)
    raw=json.dumps(receipt,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    path=H/(tag+'.receipt.json.gz')
    with path.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(raw)
    summary['receipt_sha256']=s.sha(path.read_bytes());summary['pilot']=pilot
    write_once(H/(tag+'.cohort.json'),summary)
    print(json.dumps({k:v for k,v in summary.items() if k!='selected'}),flush=True)

def run_worker():
    # A single O_EXCL lease avoids accidental duplicate workers; never auto-delete it.
    write_once(H/'worker.claimed.json',{'started_at':dt.datetime.now(PT).isoformat(),'pid':os.getpid()})
    while True:
        now=dt.datetime.now(PT);d=now.date()
        # Record whole days missed while suspended, without backfilling.
        prev=FIRST
        while prev < min(d,LAST+dt.timedelta(days=1)):
            marker=H/(str(prev)+'.claimed.json'); miss=H/(str(prev)+'.missed.json')
            if not marker.exists() and not miss.exists():
                write_once(miss,{'date':str(prev),'observed_at':now.isoformat(),'reason':'whole slot missed; no backfill'})
            prev += dt.timedelta(days=1)
        if d>LAST:return
        state=slot(now)
        if state in ('capture','missed'):
            marker=H/(str(d)+'.claimed.json');miss=H/(str(d)+'.missed.json')
            if not marker.exists() and not miss.exists():
                if state=='capture':
                    try:capture(d)
                    except Exception as e:print('capture error:',repr(e),flush=True)
                else:write_once(miss,{'date':str(d),'observed_at':now.isoformat(),'reason':'capture slot missed; no backfill'})
        time.sleep(30)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['pilot','worker']);args=p.parse_args()
    if args.mode=='pilot':capture(PILOT,pilot=True)
    else:run_worker()
