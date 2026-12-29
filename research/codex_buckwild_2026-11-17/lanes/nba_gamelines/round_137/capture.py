#!/usr/bin/env python3
"""Frozen one-shot GET-only NBA schedule/market price experiment. No results read."""
import collections, datetime as dt, hashlib, json, math, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
ET=ZoneInfo('America/New_York')
UTC=dt.timezone.utc
ALIASES={'GS':'GSW','NY':'NYK','SA':'SAS','NO':'NOP','UTAH':'UTA','WSH':'WAS','PHX':'PHO'}
DATES=['20261201','20261202','20261203']
BASE='https://api.elections.kalshi.com/trade-api/v2/events?'
def now(): return dt.datetime.now(UTC).isoformat()
def norm(s): return ALIASES.get(str(s).upper(),str(s).upper())
def sha(x): return hashlib.sha256(x).hexdigest()
def get(url):
    start=now(); ms=time.monotonic_ns()
    req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=20) as f:
        raw=f.read(12*1024*1024+1); status=f.status
    if len(raw)>12*1024*1024 or status!=200: raise ValueError('http_or_size')
    end=now(); me=time.monotonic_ns()
    return json.loads(raw),{'url':url,'start':start,'end':end,'duration_ns':me-ms,'response_sha256':sha(raw),'bytes':len(raw),'status':status}
def schedule(body,date):
    out=[]
    for e in body.get('events',[]):
        try:
            start=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'))
            if start.astimezone(ET).strftime('%Y%m%d')!=date: continue
            comp=e['competitions'][0]['competitors']
            teams=[norm(c['team']['abbreviation']) for c in comp]
            if len(teams)!=2 or len(set(teams))!=2: continue
            state=e['status']['type']['state'] if date!='20261201' else None
            out.append({'id':str(e['id']),'start':start.isoformat(),'teams':teams,'state':state})
        except (KeyError,IndexError,TypeError,ValueError): continue
    return out
def quote(m):
    def getnum(name):
        v=m.get(name+'_dollars')
        return float(v) if v is not None else float(m[name])/100
    b,a=getnum('yes_bid'),getnum('yes_ask')
    if not all(math.isfinite(v) for v in (b,a)) or not 0<b<=a<1: raise ValueError('invalid_quote')
    return b,a
def calc(b,a,x,sign,side):
    mid=(b+a)/2
    p=1/(1+math.exp(-(math.log(mid/(1-mid))+sign*.10*x)))
    if side=='NO': p=1-p; ask=1-b
    else: ask=a
    fee=.07*ask*(1-ask); stress=ask+.01
    return {'probability':p,'ask':ask,'fee_proxy':fee,'hypothetical_profit':p-ask-fee,'screen':p>ask+fee,'stress_profit':p-stress-.07*stress*(1-stress) if stress<1 else None}
def select(schedules,events,cutoff):
    counts=collections.Counter(); selected=[]; seen=set()
    prior={date:{t for e in events_ for t in e['teams']} for date,events_ in schedules.items()}
    alltarget=[(d,e) for d in DATES[1:] for e in schedules[d]]
    counts['target_schedule_games']=len(alltarget)
    for ev in events:
        ticker=ev.get('event_ticker','')
        try:
            prefix='KXNBAGAME-'
            if not ticker.startswith(prefix): continue
            datecode=ticker[len(prefix):len(prefix)+7]
            mapping={'26DEC02':'20261202','26DEC03':'20261203'}
            if datecode not in mapping: continue
            date=mapping[datecode]; counts['target_market_events']+=1
            mkts=ev['markets']; rows=[]
            for m in mkts:
                if m.get('status') not in ('active','open'):continue
                mt=m.get('ticker',''); team=norm(mt.rsplit('-',1)[-1])
                if not mt.startswith(ticker+'-'): raise ValueError('market_identity')
                b,a=quote(m)
                rows.append({'team':team,'ticker':mt,'bid':b,'ask':a,'size_fields':{k:m[k] for k in ('yes_bid_size_fp','yes_ask_size_fp','yes_bid_size','yes_ask_size','no_bid_size_fp','no_ask_size_fp') if k in m},'updated_time':m.get('updated_time')})
            if len(rows)!=2 or len({r['team'] for r in rows})!=2: raise ValueError('two_valid_markets')
            matches=[e for d,e in alltarget if d==date and set(e['teams'])=={r['team'] for r in rows}]
            if len(matches)!=1: raise ValueError('unique_schedule')
            game=matches[0]
            if game['id'] in seen: raise ValueError('duplicate_game')
            seen.add(game['id'])
            if game['state']!='pre': raise ValueError('not_pregame')
            if (dt.datetime.fromisoformat(game['start'])-cutoff).total_seconds()<95*60: raise ValueError('too_close')
            ref=min(rows,key=lambda r:r['ticker']); other=next(r for r in rows if r is not ref)
            previous=(dt.datetime.strptime(date,'%Y%m%d')-dt.timedelta(days=1)).strftime('%Y%m%d')
            x=int(ref['team'] in prior[previous])-int(other['team'] in prior[previous])
            if not x: raise ValueError('symmetric_schedule')
            out={'game_id':game['id'],'start':game['start'],'event_ticker':ticker,'reference':ref,'opponent':other['team'],'x':x,'scenarios':{}}
            for sign in (-1,1):
                for side in ('YES','NO'):out['scenarios'][f'{sign:+d}_{side}']=calc(ref['bid'],ref['ask'],x,sign,side)
            selected.append(out)
        except (KeyError,ValueError,TypeError,StopIteration,OverflowError) as ex: counts['excluded_'+str(ex)]+=1
    counts['selected_games']=len(selected)
    return selected,dict(counts)
def main():
    reads=[]; sched={}; evs=[]; error=None; complete=False
    try:
        for date in DATES:
            u='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?'+urllib.parse.urlencode({'dates':date,'limit':1000})
            body,meta=get(u); reads.append(meta); sched[date]=schedule(body,date)
        cursor=''; cursors=set()
        for _ in range(10):
            params={'series_ticker':'KXNBAGAME','status':'open','with_nested_markets':'true','limit':200}
            if cursor:params['cursor']=cursor
            body,meta=get(BASE+urllib.parse.urlencode(params)); reads.append(meta)
            if not isinstance(body.get('events'),list): raise ValueError('missing_events')
            for ev in body['events']:
                ticker=ev.get('event_ticker','')
                if ticker.startswith(('KXNBAGAME-26DEC02','KXNBAGAME-26DEC03')):
                    evs.append({'event_ticker':ticker,'markets':[{k:m[k] for k in ('ticker','status','yes_bid_dollars','yes_ask_dollars','yes_bid','yes_ask','yes_bid_size_fp','yes_ask_size_fp','yes_bid_size','yes_ask_size','no_bid_size_fp','no_ask_size_fp','updated_time') if k in m} for m in ev.get('markets',[])]})
            cursor=body.get('cursor') or ''
            if not cursor:complete=True;break
            if cursor in cursors:raise ValueError('cursor_loop')
            cursors.add(cursor)
        if not complete:raise ValueError('pagination_incomplete')
    except Exception as ex: error=f'{type(ex).__name__}: {str(ex)[:200]}'
    cutoff=dt.datetime.fromisoformat(reads[-1]['end']) if reads else dt.datetime.now(UTC)
    selected,counts=select(sched,evs,cutoff) if not error else ([],{})
    data={'protocol_sha256':sha((P/'PREREG.md').read_bytes()),'code_sha256':sha((P/'capture.py').read_bytes()),'reads':reads,'schedule':sched,'target_markets':evs,'cutoff':cutoff.isoformat(),'counts':counts,'selected':selected,'error':error,'status':'COVERAGE_FAILURE' if error else ('WAITING' if selected else 'NO_ELIGIBLE_GAMES')}
    raw=json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n'
    with (P/'cohort.json').open('x') as f:f.write(raw)
    print(json.dumps({'status':data['status'],'counts':counts,'error':error,'selected_sha256':sha(raw.encode())},sort_keys=True))
if __name__=='__main__':main()
