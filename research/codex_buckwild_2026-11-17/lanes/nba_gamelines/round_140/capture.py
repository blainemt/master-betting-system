#!/usr/bin/env python3
"""Single bounded public-data capture; deliberately never reads outcomes."""
import collections, datetime as dt, hashlib, json, math, re, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
UTC=dt.timezone.utc; ET=ZoneInfo('America/New_York')
DATES=('20261130','20261201','20261202','20261203')
# UTC offsets in December; arena's scheduled home team is only a location proxy.
ZONE={**dict.fromkeys('ATL BOS BKN CHA CLE DET IND MIA NYK ORL PHI TOR WAS'.split(),-5),
      **dict.fromkeys('CHI DAL HOU MEM MIL MIN NOP OKC SAS'.split(),-6),
      **dict.fromkeys('DEN PHO UTA'.split(),-7),
      **dict.fromkeys('GSW LAC LAL POR SAC'.split(),-8)}
ALIASES={'GS':'GSW','NY':'NYK','SA':'SAS','NO':'NOP','UTAH':'UTA','WSH':'WAS','PHX':'PHO'}
FIELDS=('ticker','event_ticker','status','title','subtitle','yes_sub_title','no_sub_title',
        'floor_strike','cap_strike','strike_type','rules_primary','rules_secondary',
        'yes_bid_dollars','yes_ask_dollars','no_bid_dollars','no_ask_dollars',
        'yes_bid','yes_ask','no_bid','no_ask','yes_bid_size_fp','yes_ask_size_fp',
        'no_bid_size_fp','no_ask_size_fp','yes_bid_size','yes_ask_size',
        'no_bid_size','no_ask_size','updated_time')
def norm(x): return ALIASES.get(str(x).upper(),str(x).upper())
def sha(b): return hashlib.sha256(b).hexdigest()
def now(): return dt.datetime.now(UTC).isoformat()
def get(url):
    start=now(); t=time.monotonic_ns()
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'paper-study/1.0','Accept':'application/json'}),timeout=25) as resp:
        raw=resp.read(12*1024*1024+1); status=resp.status
    if status!=200 or len(raw)>12*1024*1024: raise ValueError('http_or_size')
    return json.loads(raw),{'url':url,'start':start,'end':now(),'duration_ns':time.monotonic_ns()-t,'sha256':sha(raw),'bytes':len(raw),'http_status':status}
def schedule(body,date):
    rows=[]; excluded=collections.Counter()
    for e in body.get('events',[]):
        try:
            start=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'))
            if start.astimezone(ET).strftime('%Y%m%d')!=date: raise ValueError('date')
            comp=e['competitions'][0]
            if comp.get('neutralSite') is not False: raise ValueError('neutral_or_unknown')
            teams={c['homeAway']:norm(c['team']['abbreviation']) for c in comp['competitors']}
            home,away=teams['home'],teams['away']
            if len(comp['competitors'])!=2 or home==away or home not in ZONE or away not in ZONE: raise ValueError('teams_or_zone')
            # Never access previous status or score; pregame status only for target dates.
            state=e['status']['type']['state'] if date!='20261130' else None
            rows.append({'id':str(e['id']),'start':start.isoformat(),'home':home,'away':away,'state':state})
        except (KeyError,ValueError,TypeError,IndexError) as ex: excluded[str(ex)]+=1
    return rows,dict(excluded)
def exposed(sched):
    allgames=[]
    for date in DATES[1:]:
        prev=(dt.datetime.strptime(date,'%Y%m%d')-dt.timedelta(days=1)).strftime('%Y%m%d')
        for e in sched.get(date,[]):
            trips=[]; ambiguous=False
            for team in (e['home'],e['away']):
                matches=[p for p in sched.get(prev,[]) if team in (p['home'],p['away'])]
                if len(matches)>1: ambiguous=True; continue
                if matches:
                    prior=matches[0]['home']; dest=e['home']
                    if ZONE[prior]!=ZONE[dest]: trips.append({'team':team,'prior_home':prior,'target_home':dest,'offset_delta':ZONE[dest]-ZONE[prior]})
            if not ambiguous: allgames.append((date,e,trips))
    return allgames
def match_event(event,games):
    m=re.fullmatch(r'KXNBATOTAL-(\d{2}[A-Z]{3}\d{2})([A-Z]+)',str(event))
    if not m: return []
    try: venue=dt.datetime.strptime(m.group(1),'%y%b%d').date()
    except ValueError: return []
    found=[]
    for date,e,trips in games:
        if abs((venue-dt.datetime.strptime(date,'%Y%m%d').date()).days)>1: continue
        a,b=e['home'],e['away']; aa=[a]+[k for k,v in ALIASES.items() if v==a]; bb=[b]+[k for k,v in ALIASES.items() if v==b]
        if any(m.group(2) in (x+y,y+x) for x in aa for y in bb): found.append((date,e,trips))
    return found
def price(row,k):
    if row.get(k+'_dollars') is not None: return float(row[k+'_dollars'])
    if row.get(k) is not None: return float(row[k])/100
    return None
def scenarios(b,a,n,x):
    if x not in (1,2) or not all(math.isfinite(v) for v in (b,a,n)) or not(0<b<=a<1 and 0<n<1): raise ValueError('invalid_quote')
    mid=(a+b)/2; out={}
    for c in (-.12,.12):
        y=1/(1+math.exp(-(math.log(mid/(1-mid))+c*x)))
        for side,p,ask in (('YES',y,a),('NO',1-y,n)):
            fee=.07*ask*(1-ask); stress=ask+.01
            out[f'{c:+.2f}_{side}']={'probability':p,'ask':ask,'fee':fee,'edge':p-ask-fee,'stress_edge':p-stress-.07*stress*(1-stress) if stress<1 else None}
    return out
def select(sched,markets,cutoff):
    games=exposed(sched); rows=[]; counts=collections.Counter(scheduled_games=len(games),exposed_games=sum(bool(t) for _,_,t in games))
    for m in markets:
        try:
            found=match_event(m.get('event_ticker'),games)
            if len(found)!=1: raise ValueError('unmatched_or_ambiguous')
            date,e,trips=found[0]
            if not trips: raise ValueError('no_zone_crossing')
            if e['state']!='pre': raise ValueError('not_pregame')
            if (dt.datetime.fromisoformat(e['start'])-cutoff).total_seconds()<95*60: raise ValueError('too_close')
            if m.get('status') not in ('active','open'): raise ValueError('not_open')
            b,a,n=(price(m,k) for k in ('yes_bid','yes_ask','no_ask'))
            if None in (b,a,n): raise ValueError('missing_native_price')
            rows.append({'date':date,'game':e,'trips':trips,'market':m,'scenarios':scenarios(b,a,n,len(trips))})
        except (KeyError,ValueError,TypeError,OverflowError) as ex: counts['excluded_'+str(ex)]+=1
    counts['eligible_rungs']=len(rows); counts['eligible_games']=len({r['game']['id'] for r in rows})
    return rows,dict(counts)
def main():
    if (P/'cohort.json').exists(): raise SystemExit('existing cohort: no overwrite')
    reads=[]; sched={}; rejects={}; markets=[]; inventory={}; error=None; complete=False
    try:
        for d in DATES:
            url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?'+urllib.parse.urlencode({'dates':d,'limit':1000})
            body,meta=get(url); reads.append(meta); sched[d],rejects[d]=schedule(body,d)
        cursor=''; seen=set()
        for _ in range(15):
            args={'series_ticker':'KXNBATOTAL','status':'open','limit':1000}
            if cursor: args['cursor']=cursor
            body,meta=get('https://api.elections.kalshi.com/trade-api/v2/markets?'+urllib.parse.urlencode(args)); reads.append(meta)
            if not isinstance(body.get('markets'),list): raise ValueError('missing_markets')
            for m in body['markets']:
                event=str(m.get('event_ticker','')); mm=re.match(r'KXNBATOTAL-(\d{2}[A-Z]{3}\d{2})',event)
                if not mm: continue
                try: eventdate=dt.datetime.strptime(mm.group(1),'%y%b%d').date()
                except ValueError: continue
                if not dt.date(2026,11,30)<=eventdate<=dt.date(2026,12,3): continue
                inv=inventory.setdefault(event,{'count':0,'tickers':[]}); inv['count']+=1
                if len(inv['tickers'])<3: inv['tickers'].append(str(m.get('ticker','')))
                markets.append({k:m[k] for k in FIELDS if k in m})
            cursor=body.get('cursor') or ''
            if not cursor: complete=True; break
            if cursor in seen: raise ValueError('cursor_loop')
            seen.add(cursor)
        if not complete: raise ValueError('pagination_incomplete')
    except Exception as ex: error=type(ex).__name__+': '+str(ex)[:200]
    cutoff=dt.datetime.fromisoformat(reads[-1]['end']) if reads else dt.datetime.now(UTC)
    selected,counts=select(sched,markets,cutoff) if not error else ([],{})
    data={'protocol_sha256':sha((P/'PREREG.md').read_bytes()),'code_sha256':sha((P/'capture.py').read_bytes()),'reads':reads,'schedule':sched,'schedule_exclusions':rejects,'inventory':inventory,'target_markets':markets,'cutoff':cutoff.isoformat(),'counts':counts,'selected':selected,'error':error,'complete_pagination':complete,'status':'COVERAGE_FAILURE' if error else ('WAITING' if selected else 'NO_ELIGIBLE_RUNGS')}
    raw=(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (P/'cohort.json').open('xb') as f: f.write(raw)
    print(json.dumps({'status':data['status'],'counts':counts,'events':len(inventory),'market_rows':len(markets),'error':error,'sha256':sha(raw)},sort_keys=True))
if __name__=='__main__': main()
