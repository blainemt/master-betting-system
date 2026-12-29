#!/usr/bin/env python3
"""One GET-only paper capture; no account, settlement, betting, or worker."""
import base64, collections, datetime as dt, gzip, hashlib, json, math, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent
PT=ZoneInfo('America/Los_Angeles'); ET=ZoneInfo('America/New_York'); UTC=dt.timezone.utc
BASE='https://api.elections.kalshi.com/trade-api/v2/'
def sha(b): return hashlib.sha256(b).hexdigest()
def norm(x): return re.sub(r'[^a-z0-9]','',str(x).casefold())
def write_once(path, value):
    with path.open('xb') as f:
        f.write((json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()); f.flush(); os.fsync(f.fileno())
def get(url):
    out={'url':url,'start':dt.datetime.now(UTC).isoformat(),'mono_start_ns':time.monotonic_ns()}
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'}),timeout=20) as f:
            out['status']=f.status; data=f.read(12*1024*1024+1)
        if len(data)>12*1024*1024: raise ValueError('response too large')
        out.update(body_b64=base64.b64encode(data).decode(),sha256=sha(data),bytes=len(data))
    except Exception as e: out['error']=f'{type(e).__name__}: {str(e)[:200]}'
    out.update(end=dt.datetime.now(UTC).isoformat(),mono_end_ns=time.monotonic_ns()); return out
def body(r):
    if r.get('status')!=200 or 'error' in r: raise ValueError('GET failed')
    b=base64.b64decode(r['body_b64'],validate=True)
    if sha(b)!=r['sha256']: raise ValueError('hash mismatch')
    return json.loads(b)
def schedule(events,target):
    result=[]; ids=set()
    for e in events:
        try:
            eid=str(e['id']); when=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'))
            if eid in ids: raise ValueError('duplicate schedule id')
            ids.add(eid)
            if when.astimezone(ET).date()!=target or e.get('status',{}).get('type',{}).get('state')!='pre': continue
            c=e['competitions'][0]
            if c.get('neutralSite') is not True or len(c['competitors'])!=2: continue
            teams=[]
            for x in c['competitors']:
                t=x['team']; a={norm(t.get(k,'')) for k in ('displayName','shortDisplayName','location','name')};a.discard('');teams.append(a)
            result.append({'id':eid,'start':when,'teams':teams})
        except (KeyError,IndexError,TypeError): continue
    return result
def quotes(event):
    out={}; t=event['event_ticker']; markets=event['markets']
    if not isinstance(markets,list): raise ValueError('markets missing')
    for m in markets:
        if m.get('status') not in ('active','open'): continue
        name=norm(m.get('yes_sub_title','')); ticker=m.get('ticker','')
        if not name or name in out or not ticker.startswith(t+'-') or m.get('event_ticker',t)!=t: raise ValueError('ambiguous market')
        try:
            bid=float(m['yes_bid_dollars']) if m.get('yes_bid_dollars') is not None else float(m['yes_bid'])/100
            ask=float(m['yes_ask_dollars']) if m.get('yes_ask_dollars') is not None else float(m['yes_ask'])/100
        except (KeyError,TypeError,ValueError): raise ValueError('missing price')
        if not(math.isfinite(bid) and math.isfinite(ask) and 0<bid<=ask<1 and .05<=ask<=.95): raise ValueError('invalid price')
        out[name]={'ticker':ticker,'subtitle':m['yes_sub_title'],'yes_bid':bid,'yes_ask':ask,'yes_ask_size':m.get('yes_ask_size_fp',m.get('yes_ask_size'))}
    if len(out)!=2: raise ValueError('not exactly two priced teams')
    return out
def matches(names,teams):
    a,b=names; return (a in teams[0] and b in teams[1]) or (a in teams[1] and b in teams[0])
def adj(p,shift): return 1/(1+math.exp(-(math.log(p/(1-p))+shift)))
def select(schedules,events,target,cutoff):
    games=schedule(schedules,target); counts=collections.Counter(neutral_pregame_schedule=len(games)); selected=[];used=set();seen=set()
    prefix='KXNCAAMBGAME-'+target.strftime('%y%b%d').upper()
    for event in events:
        ticker=event.get('event_ticker','')
        if not ticker.startswith(prefix): continue
        if ticker in seen: raise ValueError('duplicate event')
        seen.add(ticker);counts['date_events']+=1
        try:
            q=quotes(event); found=[g for g in games if matches(list(q),g['teams'])]
            if len(found)!=1: raise ValueError('no unique neutral match')
            g=found[0]
            if g['id'] in used: raise ValueError('duplicate game')
            if (g['start']-cutoff).total_seconds()<7200: raise ValueError('too near start')
            a,b=sorted(q,key=lambda k:(-q[k]['yes_ask'],k));p=q[a]['yes_ask']/(q[a]['yes_ask']+q[b]['yes_ask'])
            selected.append({'event_ticker':ticker,'schedule_id':g['id'],'scheduled_start':g['start'].isoformat(),'neutralSite':True,'favorite':q[a],'opponent':q[b],'forecasts':{'p0':p,'plus_015':adj(p,.15),'minus_015':adj(p,-.15)}}); used.add(g['id'])
        except (ValueError,KeyError,TypeError) as e: counts['excluded_'+str(e)]+=1
    counts['selected_games']=len(selected); return selected,dict(counts)
def capture(target):
    now=dt.datetime.now(PT); date=dt.date.fromisoformat(target)
    if date==dt.date(2026,12,1): valid=(now.date()==dt.date(2026,11,30) or (now.date()==date and now.time()<dt.time(10)))
    else: valid=(dt.date(2026,12,2)<=date<=dt.date(2026,12,14) and now.date()==date and now.time()<dt.time(10))
    if not valid: raise ValueError('outside preregistered capture slot')
    write_once(H/(target+'.claimed.json'),{'at':now.isoformat(),'target':target})
    reads=[];selected=[];counts={};errors=[]
    try:
        url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':date.strftime('%Y%m%d'),'limit':1000,'groups':50})
        r=get(url);reads.append(r); sched=body(r)['events'];events=[];cursor='';seen=set();complete=False
        for _ in range(10):
            q={'series_ticker':'KXNCAAMBGAME','status':'open','with_nested_markets':'true','limit':200}
            if cursor:q['cursor']=cursor
            r=get(BASE+'events?'+urllib.parse.urlencode(q));reads.append(r);data=body(r)
            if not isinstance(data.get('events'),list): raise ValueError('events absent')
            events.extend(data['events']);cursor=data.get('cursor') or ''
            if not cursor: complete=True;break
            if cursor in seen:raise ValueError('repeated cursor')
            seen.add(cursor)
        if not complete:raise ValueError('incomplete pagination')
        cutoff=dt.datetime.fromisoformat(reads[-1]['end']);selected,counts=select(sched,events,date,cutoff)
    except Exception as e:errors.append(f'{type(e).__name__}: {str(e)[:200]}');selected=[];counts={}
    receipt={'target':target,'reads':reads,'prereg_sha256':sha((H/'PREREG.md').read_bytes()),'code_sha256':sha((H/'capture.py').read_bytes())}
    raw=json.dumps(receipt,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    path=H/(target+'.receipt.json.gz')
    with path.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(raw)
    summary={'target':target,'counts':counts,'selected':selected,'errors':errors,'receipt_sha256':sha(path.read_bytes()),'status':'NEEDS_FORWARD_DATA' if selected else 'COVERAGE_FAILURE'}
    write_once(H/(target+'.cohort.json'),summary)
    print(json.dumps({k:v for k,v in summary.items() if k!='selected'},sort_keys=True))
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('capture.py YYYY-MM-DD')
    capture(sys.argv[1])
