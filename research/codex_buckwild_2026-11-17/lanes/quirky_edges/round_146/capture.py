#!/usr/bin/env python3
"""One public, pregame capture per day; never fetches outcomes or trades."""
import collections, datetime as dt, gzip, hashlib, importlib.util, json, math, sys, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent
P=H/'capture_helpers.py'
spec=importlib.util.spec_from_file_location('round136_helpers',P)
r=importlib.util.module_from_spec(spec); spec.loader.exec_module(r)
PT=ZoneInfo('America/Los_Angeles'); ET=ZoneInfo('America/New_York'); UTC=dt.timezone.utc

def eligible(events,target):
    games=[]; ids=set()
    for e in events:
        try:
            eid=str(e['id']); when=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'))
            if eid in ids: raise ValueError('duplicate ESPN ID')
            ids.add(eid)
            local=when.astimezone(ET)
            if local.date()!=target or local.time()<dt.time(21) or e.get('status',{}).get('type',{}).get('state')!='pre':continue
            c=e['competitions'][0]
            if c.get('neutralSite') is not False or len(c['competitors'])!=2:continue
            teams={}
            for x in c['competitors']:
                side=x['homeAway']; t=x['team']
                if side not in ('home','away') or side in teams:raise ValueError('ambiguous sides')
                aliases={r.norm(t.get(k,'')) for k in ('displayName','shortDisplayName','location','name')};aliases.discard('')
                teams[side]=aliases
            if set(teams)!={'home','away'}:continue
            games.append({'id':eid,'start':when,'teams':teams})
        except (KeyError,IndexError,TypeError):continue
    return games

def select(schedules,events,target,cutoff):
    games=eligible(schedules,target); counts=collections.Counter(eligible_scheduled=len(games)); selected=[];used=set();seen=set()
    prefix='KXNCAAMBGAME-'+target.strftime('%y%b%d').upper()
    for event in events:
        ticker=event.get('event_ticker','')
        if not ticker.startswith(prefix):continue
        if ticker in seen:raise ValueError('duplicate event')
        seen.add(ticker);counts['date_events']+=1
        try:
            q=r.quotes(event); names=list(q)
            found=[]
            for g in games:
                for a,b in (names,names[::-1]):
                    if a in g['teams']['home'] and b in g['teams']['away']:found.append((g,a,b))
            if len(found)!=1:raise ValueError('no unique match')
            g,a,b=found[0]
            if g['id'] in used:raise ValueError('duplicate game')
            if (g['start']-cutoff).total_seconds()<7200:raise ValueError('too near start')
            p=q[a]['yes_ask']/(q[a]['yes_ask']+q[b]['yes_ask'])
            selected.append({'event_ticker':ticker,'schedule_id':g['id'],'scheduled_start':g['start'].isoformat(),'home':q[a],'away':q[b], 'forecasts':{'p0':p,'plus_015':r.adj(p,.15),'minus_015':r.adj(p,-.15)}});used.add(g['id'])
        except (ValueError,KeyError,TypeError) as e:counts['excluded_'+str(e)]+=1
    counts['selected_games']=len(selected);return selected,dict(counts)

def main():
    now=dt.datetime.now(PT);target=now.date()
    if not (dt.date(2026,12,1)<=target<=dt.date(2026,12,31) and dt.time(6)<=now.time()<dt.time(10)):
        raise SystemExit('outside frozen slot')
    name=target.isoformat();r.write_once(H/(name+'.claimed.json'),{'at':now.isoformat(),'target':name})
    reads=[]; selected=[];counts={};errors=[]
    try:
        url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':target.strftime('%Y%m%d'),'limit':1000,'groups':50})
        obj=r.get(url);reads.append(obj); sched=r.body(obj)['events']; events=[];cursor='';seen=set();complete=False
        for _ in range(10):
            q={'series_ticker':'KXNCAAMBGAME','status':'open','with_nested_markets':'true','limit':200}
            if cursor:q['cursor']=cursor
            obj=r.get(r.BASE+'events?'+urllib.parse.urlencode(q));reads.append(obj);data=r.body(obj)
            if not isinstance(data.get('events'),list):raise ValueError('events absent')
            events.extend(data['events']);cursor=data.get('cursor') or ''
            if not cursor:complete=True;break
            if cursor in seen:raise ValueError('repeated cursor')
            seen.add(cursor)
        if not complete:raise ValueError('incomplete pagination')
        selected,counts=select(sched,events,target,dt.datetime.fromisoformat(reads[-1]['end']))
    except Exception as e:errors.append(f'{type(e).__name__}: {str(e)[:200]}');selected=[];counts={}
    sha=lambda b:hashlib.sha256(b).hexdigest()
    receipt={'target':name,'reads':reads,'prereg_sha256':sha((H/'PREREG.md').read_bytes()),'code_sha256':sha((H/'capture.py').read_bytes()),'helper_sha256':sha(P.read_bytes())}
    raw=json.dumps(receipt,sort_keys=True,separators=(',',':'),allow_nan=False).encode();path=H/(name+'.receipt.json.gz')
    with path.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(raw)
    summary={'target':name,'counts':counts,'selected':selected,'errors':errors,'receipt_sha256':sha(path.read_bytes()),'status':'WAITING' if selected else 'COVERAGE_FAILURE'}
    r.write_once(H/(name+'.cohort.json'),summary)
    print(json.dumps({k:v for k,v in summary.items() if k!='selected'},sort_keys=True))
if __name__=='__main__':main()
