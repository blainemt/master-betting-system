#!/usr/bin/env python3
"""One-shot public GET-only pregame NBA total scenario capture; no settlements."""
import collections
import datetime as dt
import hashlib
import json
import math
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

P = Path(__file__).resolve().parent
UTC = dt.timezone.utc
ET = ZoneInfo('America/New_York')
DATES = ('20261130', '20261201', '20261202', '20261203')
ALIAS = {'GS': 'GSW', 'NY': 'NYK', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS', 'PHX': 'PHO'}
FIELDS = ('ticker','event_ticker','status','title','subtitle','yes_sub_title','no_sub_title',
          'floor_strike','cap_strike','strike_type','yes_bid_dollars','yes_ask_dollars',
          'no_bid_dollars','no_ask_dollars','yes_bid','yes_ask','no_bid','no_ask',
          'yes_bid_size_fp','yes_ask_size_fp','no_bid_size_fp','no_ask_size_fp',
          'yes_bid_size','yes_ask_size','no_bid_size','no_ask_size','updated_time')

def norm(s): return ALIAS.get(str(s).upper(), str(s).upper())
def digest(b): return hashlib.sha256(b).hexdigest()
def now(): return dt.datetime.now(UTC).isoformat()
def get(url):
    start=now(); t=time.monotonic_ns()
    req=urllib.request.Request(url, headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
    with urllib.request.urlopen(req, timeout=25) as response:
        raw=response.read(12*1024*1024+1); status=response.status
    if status!=200 or len(raw)>12*1024*1024: raise ValueError('http_or_size')
    return json.loads(raw), {'url':url,'start':start,'end':now(),'duration_ns':time.monotonic_ns()-t,
                             'response_sha256':digest(raw),'bytes':len(raw),'status':status}

def schedule(body, date):
    result=[]
    for e in body.get('events',[]):
        try:
            start=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'))
            if start.astimezone(ET).strftime('%Y%m%d')!=date: continue
            teams=[norm(c['team']['abbreviation']) for c in e['competitions'][0]['competitors']]
            if len(teams)!=2 or len(set(teams))!=2: continue
            state=e['status']['type']['state'] if date!='20261130' else None
            result.append({'id':str(e['id']),'start':start.isoformat(),'teams':teams,'state':state})
        except (KeyError,IndexError,ValueError,TypeError): continue
    return result

def match_event(event, games):
    m=re.fullmatch(r'KXNBATOTAL-(\d{2}[A-Z]{3}\d{2})([A-Z]+)',str(event))
    if not m: return []
    try: venue_date=dt.datetime.strptime(m.group(1),'%y%b%d').date()
    except ValueError: return []
    matches=[]
    for date,e,x in games:
        if abs((venue_date-dt.datetime.strptime(date,'%Y%m%d').date()).days)>1: continue
        a,b=e['teams']
        aa=[a]+[k for k,v in ALIAS.items() if v==a]
        bb=[b]+[k for k,v in ALIAS.items() if v==b]
        if any(m.group(2) in (u+v,v+u) for u in aa for v in bb): matches.append((date,e,x))
    return matches

def price(m,key):
    if m.get(key+'_dollars') is not None: return float(m[key+'_dollars'])
    if m.get(key) is not None: return float(m[key])/100
    return None

def scenarios(b,a,n,x):
    if x not in (1,2) or not all(math.isfinite(v) for v in (b,a,n)) or not (0<b<=a<1 and 0<n<1): raise ValueError('bad_quote')
    mid=(b+a)/2; out={}
    for c in (-.08,.08):
        y=1/(1+math.exp(-(math.log(mid/(1-mid))+c*x)))
        for side,p,ask in (('YES',y,a),('NO',1-y,n)):
            fee=.07*ask*(1-ask); z=ask+.01
            out[f'{c:+.2f}_{side}']={'probability':p,'ask':ask,'fee_proxy':fee,'edge':p-ask-fee,
                                     'screen':p>ask+fee,'stress_edge':p-z-.07*z*(1-z) if z<1 else None}
    return out

def select(sched, markets, cutoff):
    counts=collections.Counter(); out=[]
    prior={d:{team for event in events for team in event['teams']} for d,events in sched.items()}
    games=[]
    for date in DATES[1:]:
        previous=(dt.datetime.strptime(date,'%Y%m%d')-dt.timedelta(days=1)).strftime('%Y%m%d')
        for e in sched.get(date,[]): games.append((date,e,sum(t in prior.get(previous,set()) for t in e['teams'])))
    counts['scheduled_target_games']=len(games)
    counts['scheduled_exposed_games']=sum(x>0 for _,_,x in games)
    for m in markets:
        try:
            matches=match_event(m.get('event_ticker'),games)
            if len(matches)!=1: raise ValueError('unmatched_or_ambiguous')
            date,e,x=matches[0]
            if not x: raise ValueError('no_short_rest')
            if e['state']!='pre': raise ValueError('not_pregame')
            if (dt.datetime.fromisoformat(e['start'])-cutoff).total_seconds()<95*60: raise ValueError('too_close')
            if m.get('status') not in ('active','open'): raise ValueError('not_open')
            b=price(m,'yes_bid'); a=price(m,'yes_ask'); n=price(m,'no_ask'); source='native'
            if n is None and b is not None: n=1-b; source='derived_from_yes_bid'
            if None in (a,b,n): raise ValueError('missing_price')
            out.append({'game_id':e['id'],'date':date,'start':e['start'],'teams':e['teams'],
                        'short_rest_count':x,'market':m,'no_ask_source':source,'scenarios':scenarios(b,a,n,x)})
        except (KeyError,TypeError,ValueError,OverflowError) as ex: counts['excluded_'+str(ex)]+=1
    counts['eligible_rungs']=len(out); counts['eligible_games']=len({x['game_id'] for x in out})
    return out,dict(counts)

def main():
    if (P/'cohort.json').exists(): raise SystemExit('cohort already exists; refusing overwrite')
    reads=[]; sched={}; markets=[]; inventory={}; error=None; complete=False
    try:
        for d in DATES:
            url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?'+urllib.parse.urlencode({'dates':d,'limit':1000})
            body,meta=get(url); reads.append(meta); sched[d]=schedule(body,d)
        cursor=''; seen=set()
        for _ in range(15):
            args={'series_ticker':'KXNBATOTAL','status':'open','limit':1000}
            if cursor: args['cursor']=cursor
            body,meta=get('https://api.elections.kalshi.com/trade-api/v2/markets?'+urllib.parse.urlencode(args)); reads.append(meta)
            if not isinstance(body.get('markets'),list): raise ValueError('missing_markets')
            for m in body['markets']:
                event=str(m.get('event_ticker',''))
                # Do not retain event identifiers from the reserved Dec 4+ period.
                mm=re.match(r'KXNBATOTAL-(\d{2}[A-Z]{3}\d{2})',event)
                if mm:
                    try:
                        if dt.datetime.strptime(mm.group(1),'%y%b%d').date() >= dt.date(2026,12,4): continue
                    except ValueError: pass
                entry=inventory.setdefault(event,{'count':0,'tickers':[]}); entry['count']+=1
                if len(entry['tickers'])<3: entry['tickers'].append(str(m.get('ticker','')))
                # Save target ±1 venue-date rows to cover potential UTC versus ET dates.
                if any(event.startswith('KXNBATOTAL-'+code) for code in ('26NOV30','26DEC01','26DEC02','26DEC03')):
                    markets.append({k:m[k] for k in FIELDS if k in m})
            cursor=body.get('cursor') or ''
            if not cursor: complete=True; break
            if cursor in seen: raise ValueError('cursor_loop')
            seen.add(cursor)
        if not complete: raise ValueError('pagination_incomplete')
    except Exception as ex: error=type(ex).__name__+': '+str(ex)[:200]
    cutoff=dt.datetime.fromisoformat(reads[-1]['end']) if reads else dt.datetime.now(UTC)
    selected,counts=select(sched,markets,cutoff) if not error else ([],{})
    data={'protocol_sha256':digest((P/'PREREG.md').read_bytes()),'code_sha256':digest((P/'capture.py').read_bytes()),
          'reads':reads,'schedule':sched,'inventory':inventory,'target_markets':markets,'cutoff':cutoff.isoformat(),
          'counts':counts,'selected':selected,'error':error,'complete_pagination':complete,
          'status':'COVERAGE_FAILURE' if error else ('WAITING' if selected else 'NO_ELIGIBLE_RUNGS')}
    raw=(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (P/'cohort.json').open('xb') as f: f.write(raw)
    print(json.dumps({'status':data['status'],'counts':counts,'inventory_events':len(inventory),
                      'target_market_rows':len(markets),'error':error,'sha256':digest(raw)},sort_keys=True))
if __name__=='__main__': main()
