#!/usr/bin/env python3
"""One-shot paper-only public price capture. No trading or authenticated endpoints."""
import base64, datetime as dt, gzip, hashlib, json, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
UTC=dt.timezone.utc
TARGET='20261201'
ARENAS={'UTA','BKN','MIL','DEN','HOU','IND','ORL','DET'}
def now(): return dt.datetime.now(UTC).isoformat()
def sha(x): return hashlib.sha256(x).hexdigest()
def get(url, target_events=False):
    out={'url':url,'started_utc':now(),'started_monotonic_ns':time.monotonic_ns()}
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'paper-quirky-edges/1.0','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=20) as resp:
            out['status']=resp.status; raw=resp.read(12000001)
        if len(raw)>12000000: raise ValueError('response exceeds 12 MB')
        out['raw_sha256']=sha(raw)
        obj=json.loads(raw)
        if target_events:
            if not isinstance(obj.get('events'),list): raise ValueError('missing event list')
            safe={'events':[e for e in obj['events'] if '26DEC01' in e.get('event_ticker','')],'cursor':obj.get('cursor','')}
            encoded=json.dumps(safe,sort_keys=True,separators=(',',':')).encode()
            out['target_json_b64']=base64.b64encode(encoded).decode()
            out['target_json_sha256']=sha(encoded)
            result=safe
        else:
            out['body_b64']=base64.b64encode(raw).decode();result=obj
    except Exception as exc:
        out['error']=type(exc).__name__+': '+str(exc)[:120]; result={}
    out['ended_utc']=now();out['ended_monotonic_ns']=time.monotonic_ns()
    return out,result

def main():
    if dt.datetime.now(ZoneInfo('America/Los_Angeles')).date()!=dt.date(2026,12,1): raise SystemExit('outside Dec 1 PT collection date')
    claim=P/'capture.claimed.json'
    with claim.open('x') as f: json.dump({'claimed_utc':now()},f)
    receipts=[];errors=[]
    def read(url,target_events=False):
        r,d=get(url,target_events);receipts.append(r)
        if 'error' in r or r.get('status')!=200: errors.append({'url':url,'problem':r.get('error','HTTP '+str(r.get('status')))})
        return d
    meta=read('https://api.elections.kalshi.com/trade-api/v2/series/KXNBAAST')
    if meta.get('series',{}).get('ticker')!='KXNBAAST': errors.append({'stage':'series metadata mismatch'})
    sched=read('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates='+TARGET+'&limit=1000')
    games=sched.get('events')
    if not isinstance(games,list): errors.append({'stage':'missing schedule'});games=[]
    visitor_ids=set();eligible=0
    for e in games:
        competitions=e.get('competitions',[])
        if len(competitions)!=1 or competitions[0].get('status',{}).get('type',{}).get('state')!='pre':
            errors.append({'stage':'schedule not wholly pregame or ambiguous'});continue
        sides=competitions[0].get('competitors',[])
        home=[s for s in sides if s.get('homeAway')=='home'];away=[s for s in sides if s.get('homeAway')=='away']
        if len(home)==len(away)==1 and home[0].get('team',{}).get('abbreviation') in ARENAS:
            eligible+=1
            if away[0].get('team',{}).get('id'): visitor_ids.add(str(away[0]['team']['id']))
            else: errors.append({'stage':'visitor roster id missing'})
    if errors:
        save(receipts,errors,eligible,0,False);return
    for team in sorted(visitor_ids):
        read('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/'+urllib.parse.quote(team,safe='')+'/roster')
    events=[];cursor='';seen=set();complete=False
    for _ in range(30):
        q={'series_ticker':'KXNBAAST','status':'open','with_nested_markets':'true','limit':200}
        if cursor:q['cursor']=cursor
        page=read('https://api.elections.kalshi.com/trade-api/v2/events?'+urllib.parse.urlencode(q),True)
        if not isinstance(page.get('events'),list): errors.append({'stage':'event page invalid'});break
        events.extend(page['events']);cursor=page.get('cursor') or ''
        if not cursor:complete=True;break
        if cursor in seen:errors.append({'stage':'repeated cursor'});break
        seen.add(cursor)
    if not complete:errors.append({'stage':'pagination incomplete'})
    save(receipts,errors,eligible,len(events),complete)

def save(receipts,errors,eligible,n_events,complete):
    obj={'target_et':'2026-12-01','prereg_sha256':sha((P/'PREREG.md').read_bytes()),'code_sha256':sha((P/'capture.py').read_bytes()),'events_pagination_complete':complete,'errors':errors,'receipts':receipts}
    data=json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    with (P/'receipt.json.gz').open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(data)
    print(json.dumps({'receipt_sha256':sha((P/'receipt.json.gz').read_bytes()),'requests':len(receipts),'eligible_home_venues_schedule_only':eligible,'target_event_count':n_events,'pagination_complete':complete,'errors':errors}))
if __name__=='__main__': main()
