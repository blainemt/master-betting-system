#!/usr/bin/env python3
"""One-shot, public GET-only prospective NBA total-ladder scenarios."""
import collections, datetime as dt, hashlib, json, math, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
UTC=dt.timezone.utc
ET=ZoneInfo('America/New_York')
DATES=('20261201','20261202','20261203')
ALIASES={'GS':'GSW','NY':'NYK','SA':'SAS','NO':'NOP','UTAH':'UTA','WSH':'WAS','PHX':'PHO'}
FIELDS=('ticker','event_ticker','status','title','subtitle','yes_sub_title','no_sub_title','floor_strike','cap_strike','strike_type','yes_bid_dollars','yes_ask_dollars','no_bid_dollars','no_ask_dollars','yes_bid','yes_ask','no_bid','no_ask','yes_bid_size_fp','yes_ask_size_fp','no_bid_size_fp','no_ask_size_fp','yes_bid_size','yes_ask_size','no_bid_size','no_ask_size','updated_time')
def sha(b): return hashlib.sha256(b).hexdigest()
def now(): return dt.datetime.now(UTC).isoformat()
def norm(s): return ALIASES.get(str(s).upper(),str(s).upper())
def fetch(url):
    start=now(); t=time.monotonic_ns()
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'}),timeout=25) as f:
        raw=f.read(12*1024*1024+1); status=f.status
    if len(raw)>12*1024*1024 or status!=200: raise ValueError('HTTP_or_size')
    return json.loads(raw),{'url':url,'start':start,'end':now(),'duration_ns':time.monotonic_ns()-t,'response_sha256':sha(raw),'bytes':len(raw),'status':status}
def schedule(body,date):
    out=[]
    for e in body.get('events',[]):
        try:
            start=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'))
            if start.astimezone(ET).strftime('%Y%m%d')!=date: continue
            teams=[norm(x['team']['abbreviation']) for x in e['competitions'][0]['competitors']]
            if len(teams)!=2 or len(set(teams))!=2: continue
            state=e['status']['type']['state'] if date!='20261201' else None
            out.append({'id':str(e['id']),'start':start.isoformat(),'teams':teams,'state':state})
        except (KeyError,IndexError,TypeError,ValueError): continue
    return out
def num(m,key):
    if m.get(key+'_dollars') is not None: return float(m[key+'_dollars'])
    if m.get(key) is not None: return float(m[key])/100
    return None
def scenarios(b,a,no_ask):
    if not all(math.isfinite(x) for x in (b,a,no_ask)) or not (0<b<=a<1 and 0<no_ask<1): raise ValueError('bad_quote')
    mid=(b+a)/2; out={}
    for c in (-.1,.1):
        p=1/(1+math.exp(-(math.log(mid/(1-mid))+c)))
        for side,prob,ask in (('YES',p,a),('NO',1-p,no_ask)):
            f=.07*ask*(1-ask); z=ask+.01
            out[f'{c:+.1f}_{side}']={'probability':prob,'ask':ask,'fee_proxy':f,'hypothetical_profit':prob-ask-f,'screen':prob>ask+f,'stress_profit':prob-z-.07*z*(1-z) if z<1 else None}
    return out
def select(sched,markets,cutoff):
    counts=collections.Counter(); out=[]
    prior={d:{t for e in es for t in e['teams']} for d,es in sched.items()}
    games=[]
    for date in DATES[1:]:
        for e in sched[date]:
            prev=(dt.datetime.strptime(date,'%Y%m%d')-dt.timedelta(days=1)).strftime('%Y%m%d')
            games.append((date,e,any(t in prior[prev] for t in e['teams'])))
    counts['scheduled_target_games']=len(games)
    counts['scheduled_exposure_games']=sum(int(x[2]) for x in games)
    for m in markets:
        try:
            ticker=m['event_ticker']; matches=[]
            for date,e,exposed in games:
                code=dt.datetime.strptime(date,'%Y%m%d').strftime('%y%b%d').upper()
                t=e['teams']
                if ticker in ('KXNBATOTAL-'+code+t[0]+t[1],'KXNBATOTAL-'+code+t[1]+t[0]): matches.append((date,e,exposed))
            if len(matches)!=1: raise ValueError('unmatched_or_ambiguous_event')
            date,e,exposed=matches[0]
            if not exposed: raise ValueError('no_prior_day_schedule')
            if e['state']!='pre': raise ValueError('not_pregame')
            if (dt.datetime.fromisoformat(e['start'])-cutoff).total_seconds()<95*60: raise ValueError('too_close')
            if m.get('status') not in ('active','open'): raise ValueError('not_open')
            b,a=num(m,'yes_bid'),num(m,'yes_ask'); n=num(m,'no_ask'); source='native'
            if n is None and b is not None: n=1-b; source='derived_from_yes_bid'
            if None in (b,a,n): raise ValueError('missing_price')
            sc=scenarios(b,a,n)
            out.append({'game_id':e['id'],'date':date,'start':e['start'],'teams':e['teams'],'event_ticker':ticker,'market':m,'no_ask_source':source,'scenarios':sc})
        except (KeyError,TypeError,ValueError,OverflowError) as ex: counts['excluded_'+str(ex)]+=1
    counts['eligible_rungs']=len(out); counts['eligible_games']=len({x['game_id'] for x in out})
    return out,dict(counts)
def main():
    reads=[]; sched={}; markets=[]; error=None; complete=False
    try:
        for d in DATES:
            url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?'+urllib.parse.urlencode({'dates':d,'limit':1000})
            body,meta=fetch(url); reads.append(meta); sched[d]=schedule(body,d)
        cursor=''; seen=set()
        for _ in range(15):
            args={'series_ticker':'KXNBATOTAL','status':'open','limit':1000}
            if cursor:args['cursor']=cursor
            body,meta=fetch('https://api.elections.kalshi.com/trade-api/v2/markets?'+urllib.parse.urlencode(args)); reads.append(meta)
            if not isinstance(body.get('markets'),list):raise ValueError('missing_markets')
            for m in body['markets']:
                if str(m.get('event_ticker','')).startswith(('KXNBATOTAL-26DEC02','KXNBATOTAL-26DEC03')):
                    markets.append({k:m[k] for k in FIELDS if k in m})
            cursor=body.get('cursor') or ''
            if not cursor:complete=True;break
            if cursor in seen:raise ValueError('cursor_loop')
            seen.add(cursor)
        if not complete:raise ValueError('pagination_incomplete')
    except Exception as ex:error=type(ex).__name__+': '+str(ex)[:200]
    cutoff=dt.datetime.fromisoformat(reads[-1]['end']) if reads else dt.datetime.now(UTC)
    selected,counts=select(sched,markets,cutoff) if not error else ([],{})
    data={'protocol_sha256':sha((P/'PREREG.md').read_bytes()),'code_sha256':sha((P/'capture.py').read_bytes()),'reads':reads,'schedule':sched,'target_markets':markets,'cutoff':cutoff.isoformat(),'counts':counts,'selected':selected,'error':error,'status':'COVERAGE_FAILURE' if error else ('WAITING' if selected else 'NO_ELIGIBLE_RUNGS')}
    raw=(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (P/'cohort.json').open('xb') as f:f.write(raw)
    print(json.dumps({'status':data['status'],'counts':counts,'error':error,'sha256':sha(raw)},sort_keys=True))
if __name__=='__main__':main()
