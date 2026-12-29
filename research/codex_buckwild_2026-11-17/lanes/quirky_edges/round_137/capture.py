#!/usr/bin/env python3
"""Single immutable public-data capture. Never requests account or settlement data."""
import base64, collections, datetime as dt, gzip, hashlib, itertools, json, math, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent; UTC=dt.timezone.utc; ET=ZoneInfo('America/New_York'); PT=ZoneInfo('America/Los_Angeles')
def sha(b): return hashlib.sha256(b).hexdigest()
def norm(x): return re.sub(r'[^a-z0-9]','',str(x).lower())
def get(url):
    d={'url':url,'start':dt.datetime.now(UTC).isoformat(),'monotonic_ns':time.monotonic_ns()}
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'}),timeout=20) as f: d['status']=f.status; b=f.read(12000001)
        if len(b)>12000000: raise ValueError('oversize response')
        d.update(body_b64=base64.b64encode(b).decode(),sha256=sha(b))
    except Exception as e: d['error']=type(e).__name__+': '+str(e)[:160]
    d['end']=dt.datetime.now(UTC).isoformat();return d
def body(r):
    if r.get('status')!=200 or 'error' in r: raise ValueError('request failed')
    b=base64.b64decode(r['body_b64'],validate=True)
    if sha(b)!=r['sha256']: raise ValueError('hash mismatch')
    return json.loads(b)
def price(m,key):
    x=m.get(key+'_dollars'); x=float(x) if x is not None else float(m[key])/100
    if not math.isfinite(x) or not 0<x<1: raise ValueError('invalid price')
    return x
def size(m,key):
    x=m.get(key+'_size_fp',m.get(key+'_size'))
    if x is None or not math.isfinite(float(x)) or float(x)<=0: raise ValueError('missing size')
    return float(x)
def parse_market(m):
    if m.get('status') not in ('active','open'): raise ValueError('inactive')
    # A numeric floor_strike is only a candidate; settlement semantics are separately unverified.
    strike=float(m['floor_strike'])
    if not math.isfinite(strike): raise ValueError('invalid strike')
    ya,yb,na,nb=(price(m,k) for k in ('yes_ask','yes_bid','no_ask','no_bid'))
    if yb>ya or nb>na: raise ValueError('crossed book')
    return {'ticker':m['ticker'],'strike':strike,'yes_ask':ya,'no_ask':na,'yes_size':size(m,'yes_ask'),'no_size':size(m,'no_ask'),'rules_primary':m.get('rules_primary'),'rules_secondary':m.get('rules_secondary'),'subtitle':m.get('yes_sub_title')}
def fee(p): return .07*p*(1-p)
def pair(low,high):
    a,b=low['yes_ask'],high['no_ask']; c=a+b+fee(a)+fee(b)
    stress=(a+.01+b+.01+fee(a+.01)+fee(b+.01)) if a+.01<1 and b+.01<1 else None
    return {'low':low,'high':high,'cost':c,'margin':1-c,'stressed_cost':stress,'stressed_margin':None if stress is None else 1-stress,'reverse_cost':high['yes_ask']+low['no_ask']+fee(high['yes_ask'])+fee(low['no_ask']),'terms_status':'UNVERIFIED'}
def choose(markets):
    good=[]; failures=collections.Counter()
    for m in markets:
        try:good.append(parse_market(m))
        except (KeyError,TypeError,ValueError) as e:failures[str(e)]+=1
    pairs=[pair(a,b) for a,b in itertools.permutations(good,2) if a['strike']<b['strike']]
    pairs.sort(key=lambda p:(p['cost'],p['low']['ticker'],p['high']['ticker']))
    return (pairs[0] if pairs else None),dict(failures),len(good)
def schedules(events,target):
    out=[];seen=set()
    for e in events:
        try:
            if e['status']['type']['state']!='pre':continue
            start=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'))
            if start.astimezone(ET).date()!=target:continue
            c=e['competitions'][0]; teams=c['competitors']
            if len(teams)!=2:continue
            a,b=[norm(x['team']['abbreviation']) for x in teams]
            if not a or not b or a==b:continue
            ident=str(e['id'])
            if ident in seen:raise ValueError('duplicate schedule id')
            seen.add(ident);out.append({'id':ident,'start':start,'keys':{a+b,b+a}})
        except (KeyError,TypeError,IndexError):continue
    return out
def select(sched,events,target,cutoff):
    games=schedules(sched,target); out=[]; counts=collections.Counter(schedule_pregame=len(games));used=set();seen=set()
    prefix='KXNCAAMBTOTAL-'+target.strftime('%y%b%d').upper()
    for e in events:
        t=e.get('event_ticker','')
        if not t.startswith(prefix):continue
        counts['date_events']+=1
        if t in seen: raise ValueError('duplicate event')
        seen.add(t);key=norm(t[len(prefix):]); matches=[g for g in games if key in g['keys']]
        if len(matches)!=1:counts['unmatched_or_ambiguous']+=1;continue
        g=matches[0]
        if g['id'] in used:counts['duplicate_game']+=1;continue
        if (g['start']-cutoff).total_seconds()<7200:counts['too_near_start']+=1;continue
        p,failed,n=choose(e.get('markets',[]));counts['valid_markets']+=n
        for k,v in failed.items():counts['market_excluded_'+k]+=v
        if p is None:counts['no_valid_pair']+=1;continue
        used.add(g['id']);out.append({'event_ticker':t,'schedule_id':g['id'],'scheduled_start':g['start'].isoformat(),'pair':p})
    counts['selected_games']=len(out);return out,dict(counts)
def write_once(path,data):
    with path.open('xb') as f:f.write((json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n').encode());f.flush();os.fsync(f.fileno())
def capture():
    now=dt.datetime.now(PT);target=dt.date(2026,12,10)
    if now.date()!=dt.date(2026,11,30):raise ValueError('outside amended slot')
    write_once(H/'dec10.claimed.json',{'at':now.isoformat(),'target':target.isoformat()})
    reads=[]; out=[];counts={};errors=[]
    try:
        u='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':'20261210','limit':1000,'groups':50})
        r=get(u);reads.append(r);sched=body(r)['events'];events=[];cursor='';seen=set();complete=False
        for _ in range(10):
            q={'series_ticker':'KXNCAAMBTOTAL','status':'open','with_nested_markets':'true','limit':200}
            if cursor:q['cursor']=cursor
            r=get('https://api.elections.kalshi.com/trade-api/v2/events?'+urllib.parse.urlencode(q));reads.append(r);d=body(r);events.extend(d['events']);cursor=d.get('cursor') or ''
            if not cursor:complete=True;break
            if cursor in seen:raise ValueError('repeated cursor')
            seen.add(cursor)
        if not complete:raise ValueError('incomplete pagination')
        out,counts=select(sched,events,target,dt.datetime.fromisoformat(reads[-1]['end']))
    except Exception as e:errors.append(type(e).__name__+': '+str(e)[:160]);out=[];counts={}
    rec={'reads':reads,'prereg_sha256':sha((H/'PREREG.md').read_bytes()),'amendment_sha256':sha((H/'PREREG_v2.md').read_bytes()),'amendment3_sha256':sha((H/'PREREG_v3.md').read_bytes()),'code_sha256':sha((H/'capture.py').read_bytes())}
    raw=json.dumps(rec,sort_keys=True,separators=(',',':'),allow_nan=False).encode();path=H/'dec10.receipt.json.gz'
    with path.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(raw)
    s={'target':target.isoformat(),'counts':counts,'selected':out,'errors':errors,'receipt_sha256':sha(path.read_bytes())}
    write_once(H/'dec10.cohort.json',s); print(json.dumps({'counts':counts,'errors':errors},sort_keys=True))
if __name__=='__main__':capture()
