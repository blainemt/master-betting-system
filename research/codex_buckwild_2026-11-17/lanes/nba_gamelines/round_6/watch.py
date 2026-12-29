#!/usr/bin/env python3
"""Bounded read-only NBA forward watch. No authenticated or write API calls."""
import argparse, datetime as dt, fcntl, hashlib, json, math, pathlib, re, time
import urllib.parse, urllib.request
from zoneinfo import ZoneInfo

HERE=pathlib.Path(__file__).resolve().parent
UTC=dt.timezone.utc; PT=ZoneInfo('America/Los_Angeles'); ET=ZoneInfo('America/New_York')
FIRST=dt.date(2026,11,25); LAST=dt.date(2026,12,22)
SERIES=('KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL')
TERMS={'KXNBAGAME':'BASKETBALLGAMEWIN.pdf','KXNBASPREAD':'BASKETBALLSPREADS.pdf','KXNBATOTAL':'BASKETBALLTOTALS.pdf','KXNBATEAMTOTAL':'BASKETBALLTOTALS.pdf'}
TERM_HASH={'BASKETBALLGAMEWIN.pdf':'7db0904a1d578a2bca0f6a1f55d0d7962d32b76ce5fafb0e23823e5444381556','BASKETBALLSPREADS.pdf':'08600ed5445d656704c6364de320442f884a2d8fca28778f1568befb4db2303e','BASKETBALLTOTALS.pdf':'c48fb1f6bd54fa6a2298e9f6c75b4c0ce31009ad609719ef119e179429652217'}
ALIASES={'NY':'NYK','GS':'GSW','SA':'SAS','NO':'NOP','UTAH':'UTA','PHO':'PHX'}
API='https://api.elections.kalshi.com/trade-api/v2/'

def now(): return dt.datetime.now(UTC)
def stamp(t): return t.astimezone(UTC).isoformat(timespec='microseconds')
def parse(t):
    x=dt.datetime.fromisoformat(str(t).replace('Z','+00:00'))
    if x.tzinfo is None: raise ValueError('missing timezone')
    return x.astimezone(UTC)
def read(name):
    p=HERE/name
    if not p.exists(): return []
    with p.open(encoding='utf-8') as f: return [json.loads(line) for line in f if line.strip()]
def append(name,row):
    with (HERE/name).open('a',encoding='utf-8') as f:
        f.write(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n'); f.flush()
def fetch(url):
    started=now()
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'NBA-forward-research/1.0'}),timeout=12) as r: raw=r.read(4_000_001)
    done=now()
    if len(raw)>4_000_000: raise ValueError('response too large')
    return json.loads(raw),stamp(started),stamp(done),hashlib.sha256(raw).hexdigest()
def is_window(issue,start,receipt,begin):
    return 900 <= (start-issue).total_seconds() <= 3600 and begin<=receipt<=issue<start and (issue-receipt).total_seconds()<=600

def scoreboard(day):
    # Never request a scoreboard whose date is sealed, even if it includes some eligible games.
    if not FIRST<=day<=LAST: raise ValueError('outside authorized dates')
    url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?'+urllib.parse.urlencode({'dates':day.strftime('%Y%m%d'),'limit':200})
    body,begin,end,digest=fetch(url); events=[]
    for e in body.get('events',[]):
        try:
            start=parse(e['date']); date=start.astimezone(PT).date()
            if not FIRST<=date<=LAST: continue
            c=e['competitions'][0]; teams={x['homeAway']:x for x in c['competitors']}
            def t(side):
                x=teams[side]; z=x['team']; abbr=z['abbreviation']; return {'abbr':ALIASES.get(abbr,abbr),'location':z['location'],'name':z['displayName'],'score':x.get('score')}
            events.append({'event_id':e['id'],'start_utc':stamp(start),'day_pt':date.isoformat(),'home':t('home'),'away':t('away'),'state':c['status']['type']['state'],'completed':c['status']['type']['completed']})
        except (KeyError,ValueError,IndexError,TypeError): continue
    return events,{'source_day':day.isoformat(),'request_started_at':begin,'received_at':end,'sha256':digest}

def listing(series,event):
    cursor=''; out=[]; receipts=[]; cursors=set()
    for _ in range(10):
        q={'event_ticker':event,'limit':200}
        if cursor: q['cursor']=cursor
        body,begin,end,digest=fetch(API+'markets?'+urllib.parse.urlencode(q))
        out.extend(body.get('markets',[]));receipts.append({'started':begin,'received':end,'sha256':digest,'count':len(body.get('markets',[]))})
        cursor=body.get('cursor') or ''
        if not cursor: return out,receipts,True
        if cursor in cursors: break
        cursors.add(cursor)
    return out,receipts,False

def model_means(e,issue,history):
    valid={}
    for r in history:
        try:
            if parse(r['received_at'])>=issue or parse(r['start_utc'])>=issue or r['event_id']==e['event_id']: continue
            valid[r['event_id']]=r
        except (KeyError,ValueError): continue
    def stats(team):
        gs=sorted([x for x in valid.values() if team in (x['home_abbr'],x['away_abbr'])],key=lambda x:parse(x['start_utc']),reverse=True)[:10]
        weights=[.85**i for i in range(len(gs))]; den=5+sum(weights)
        scored=[x['home_score'] if team==x['home_abbr'] else x['away_score'] for x in gs]
        allowed=[x['away_score'] if team==x['home_abbr'] else x['home_score'] for x in gs]
        return (560+sum(w*x for w,x in zip(weights,scored)))/den,(560+sum(w*x for w,x in zip(weights,allowed)))/den,len(gs)
    ho,hd,hn=stats(e['home']['abbr']);ao,ad,an=stats(e['away']['abbr'])
    return 112+.5*(ho-112+ad-112)+1.5,112+.5*(ao-112+hd-112)-1.5,hn,an

def recent_flags(e, issue, history):
    """Return observed-final start-based flags and as-of provenance; missing is not no B2B."""
    start=parse(e['start_utc']); by_id={}
    for r in history:
        try:
            prev=parse(r['start_utc']); receipt=parse(r['received_at']); eid=r['event_id']
            if not eid or eid==e['event_id'] or not prev<receipt<issue or not prev<start: continue
            if eid not in by_id or receipt>parse(by_id[eid]['received_at']): by_id[eid]=r
        except (KeyError,ValueError,TypeError): continue
    out={}
    for side in ('home','away'):
        team=e[side]['abbr']; candidates=[]
        for r in by_id.values():
            if team not in (r.get('home_abbr'),r.get('away_abbr')): continue
            prev=parse(r['start_utc']); hours=(start-prev).total_seconds()/3600
            if 0<hours<=36: candidates.append((prev,r,hours))
        if candidates:
            _,r,hours=max(candidates,key=lambda x:(x[0],str(x[1]['event_id'])))
            out[side]={'flag':1,'event_id':r['event_id'],'start_utc':r['start_utc'],'received_at':r['received_at'],'hours_between_starts':hours}
        else: out[side]={'flag':0,'event_id':None,'start_utc':None,'received_at':None,'hours_between_starts':None}
    return out

def identify(e,m,series):
    # Exact independently obtained location names and full native rule form; unexpected forms fail closed.
    h=e['home'];a=e['away']; rule=m.get('rules_primary',''); suffix=f" in the {a['location']} vs {h['location']} Pro Basketball game originally scheduled for "
    try: etdate=parse(e['start_utc']).astimezone(ET).strftime('%b %-d, %Y')
    except ValueError: return None
    if m.get('market_type')!='binary' or m.get('status')!='active' or h['location']==a['location']: return None
    if not rule.endswith(etdate+', then the market resolves to Yes.'): return None
    if series=='KXNBAGAME':
        for team in (h,a):
            if rule==f"If {team['location']} wins the {a['location']} vs {h['location']} Pro Basketball game originally scheduled for {etdate}, then the market resolves to Yes.": return ('win',team['abbr'],0.)
        return None
    strike=m.get('floor_strike')
    if not isinstance(strike,(int,float)) or not math.isfinite(strike) or abs(strike*2-round(strike*2))>1e-9 or float(strike).is_integer() or m.get('strike_type')!='greater': return None
    num=f'{strike:g}'
    if series=='KXNBASPREAD':
        for t in (h,a):
            if rule==f"If {t['location']} wins by more than {num} points"+suffix+f"{etdate}, then the market resolves to Yes.": return ('spread',t['abbr'],float(strike))
    if series=='KXNBATOTAL' and rule==f'If over {num} total points are scored'+suffix+f'{etdate}, then the market resolves to Yes.': return ('total',None,float(strike))
    if series=='KXNBATEAMTOTAL':
        for t in (h,a):
            if rule==f"If {t['location']} scores more than {num} points"+suffix+f"{etdate}, then the market resolves to Yes.": return ('team_total',t['abbr'],float(strike))
    return None

def probability(kind,team,strike,e,hm,am):
    if kind in ('win','spread'): mean=hm-am if team==e['home']['abbr'] else am-hm;sd=13*math.sqrt(1.8)
    elif kind=='total': mean=hm+am;sd=13*math.sqrt(2.2)
    elif kind=='team_total': mean=hm if team==e['home']['abbr'] else am;sd=13
    else: return None
    return .5*math.erfc((strike-mean)/(sd*math.sqrt(2)))

def num(x):
    try:
        v=float(x);return v if math.isfinite(v) else None
    except (ValueError,TypeError): return None

def inventory(day,one=False):
    today=now().astimezone(PT).date()
    if not FIRST<=day<=LAST or day>today+dt.timedelta(days=1): raise ValueError('inventory date not permitted')
    es,receipt=scoreboard(day);games=[e for e in es if e['day_pt']==day.isoformat()]
    append('schedule_receipts.jsonl',{'receipt':receipt,'games':games})
    # Audit only one future game; full-day census must be obtained during actual watch.
    if one: games=games[:1]
    checked=[]
    for e in games:
        code=parse(e['start_utc']).astimezone(ET).strftime('%y%b%d').upper()+e['away']['abbr']+e['home']['abbr']
        for s in SERIES:
            try:
                markets,pages,complete=listing(s,s+'-'+code)
                append('inventory_markets.jsonl',{'event':e,'series':s,'pages':pages,'complete':complete,'markets':markets,'inference':False})
                checked.append({'event_id':e['event_id'],'series':s,'event_ticker':s+'-'+code,'count':len(markets),'matched':sum(identify(e,m,s) is not None for m in markets),'pages':pages,'complete':complete})
            except (OSError,ValueError) as exc: checked.append({'event_id':e['event_id'],'series':s,'error':type(exc).__name__})
    append('inventory_receipts.jsonl',{'at':stamp(now()),'day_pt':day.isoformat(),'scheduled_games':len(es),'sampled_games':len(games),'listings':checked,'inference':False})
    print(json.dumps({'schedule_games':len([e for e in es if e['day_pt']==day.isoformat()]),'sampled_games':len(games),'listings':[{k:v for k,v in x.items() if k not in ('pages',)} for x in checked]}))

def verify_terms():
    # Pin both the series-to-rulebook mapping and PDF bytes; any rule change fails closed.
    pdfs={}; verified={}
    for s in SERIES:
        name=TERMS[s];expected='https://assets.kalshi.com/contract_terms/'+name
        try:
            meta,begin,end,digest=fetch(API+'series/'+s)
            if name not in pdfs:
                with urllib.request.urlopen(expected,timeout=12) as r: raw=r.read(1_000_001)
                if len(raw)>1_000_000: raise ValueError('terms too large')
                pdfs[name]=hashlib.sha256(raw).hexdigest()
            ok=meta.get('series',{}).get('ticker')==s and meta['series'].get('contract_terms_url')==expected and pdfs[name]==TERM_HASH[name]
            append('terms_receipts.jsonl',{'series':s,'received_at':stamp(now()),'series_sha256':digest,'url':expected,'pdf_sha256':pdfs[name],'verified':ok})
            verified[s]=ok
        except (OSError,ValueError,KeyError): verified[s]=False
    return verified

def schedule_for_pt_day(day):
    events={}; conflicts=set(); errors=[]; receipts=[]
    for source_day in (day,day+dt.timedelta(days=1)):
        if not FIRST<=source_day<=LAST:
            errors.append({'source_day':source_day.isoformat(),'error':'outside_authorized_dates'});continue
        try:
            found,receipt=scoreboard(source_day);receipts.append(receipt)
            append('schedule_receipts.jsonl',{'receipt':receipt,'games':found})
            for e in found:
                if e['day_pt']!=day.isoformat(): continue
                old=events.get(e['event_id'])
                identity=lambda x:(x['start_utc'],x['home']['abbr'],x['away']['abbr'],x['state'],x['completed'])
                if old and identity(old[0])!=identity(e): conflicts.add(e['event_id'])
                else: events[e['event_id']]=(e,receipt,source_day)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            errors.append({'source_day':source_day.isoformat(),'error':type(exc).__name__})
    for key in conflicts: events.pop(key,None)
    return list(events.values()),receipts,errors,sorted(conflicts)

def capture():
    t=now();day=t.astimezone(PT).date()
    if not FIRST<=day<=LAST: print('outside cohort');return
    items,receipts,errors,conflicts=schedule_for_pt_day(day)
    hist=read('score_receipts.jsonl')
    for e,receipt,source_day in items:
        if e['completed'] is True and e['state']=='post' and parse(e['start_utc'])<parse(receipt['received_at']):
            hs=num(e['home']['score']);as_=num(e['away']['score'])
            if hs is not None and as_ is not None and hs>=0 and as_>=0:
                row={'event_id':e['event_id'],'start_utc':e['start_utc'],'received_at':receipt['received_at'],'home_abbr':e['home']['abbr'],'away_abbr':e['away']['abbr'],'home_score':hs,'away_score':as_,'sha256':receipt['sha256']}
                if not any(x['event_id']==row['event_id'] and x['home_score']==hs and x['away_score']==as_ for x in hist): append('score_receipts.jsonl',row);hist.append(row)
    seen={r['ticker'] for r in read('forecasts.jsonl')};results=[];issued=0
    append('coverage_receipts.jsonl',{'day_pt':day.isoformat(),'at':stamp(t),'scheduled_event_ids':[e['event_id'] for e,_,_ in items],'sources':receipts,'errors':errors,'conflicts':conflicts})
    if errors or conflicts:
        append('runs.jsonl',{'at':stamp(t),'type':'capture','errors':errors,'conflicts':conflicts,'results':[]});print('schedule incomplete; capture refused');return
    if not any(e['state']=='pre' and 900<=(parse(e['start_utc'])-now()).total_seconds()<=3600 for e,_,_ in items):
        append('runs.jsonl',{'at':stamp(t),'type':'capture','results':[]});print('no eligible games');return
    verified=verify_terms()
    for e,receipt,source_day in items:
        start=parse(e['start_utc'])
        if e['state']!='pre' or not 900<=(start-now()).total_seconds()<=3600: continue
        code=start.astimezone(ET).strftime('%y%b%d').upper()+e['away']['abbr']+e['home']['abbr']
        for s in SERIES:
            try:
                markets,pages,complete=listing(s,s+'-'+code)
                fresh,_=scoreboard(source_day)
                game=next((x for x in fresh if x['event_id']==e['event_id']),None)
                if game is None or game['state']!='pre' or game['start_utc']!=e['start_utc'] or game['home']['abbr']!=e['home']['abbr'] or game['away']['abbr']!=e['away']['abbr']:
                    results.append({'event_id':e['event_id'],'series':s,'error':'schedule_changed'});continue
                for m in markets:
                    issue=now();tick=m.get('ticker','')
                    if not tick or tick in seen or m.get('event_ticker')!=s+'-'+code: continue
                    if not complete or not pages or not all(is_window(issue,start,parse(pg['received']),parse(pg['started'])) for pg in pages): continue
                    ident=identify(e,m,s) if verified.get(s,False) else None
                    hm,am,hn,an=model_means(e,issue,hist);p=probability(*ident,e,hm,am) if ident else None
                    flags=recent_flags(e,issue,hist)
                    hf=flags['home']['flag'];af=flags['away']['flag']
                    p_penalty=probability(*ident,e,hm-hf,am-af) if ident else None
                    p_boost=probability(*ident,e,hm+hf,am+af) if ident else None
                    ya=num(m.get('yes_ask_dollars'));yb=num(m.get('yes_bid_dollars'));na=num(m.get('no_ask_dollars'));nb=num(m.get('no_bid_dollars'))
                    ys=num(m.get('yes_ask_size_fp'));ns=num(m.get('yes_bid_size_fp'))
                    append('forecasts.jsonl',{'issued_at':stamp(issue),'game_date_pt':e['day_pt'],'start_utc':e['start_utc'],'event_id':e['event_id'],'series':s,'ticker':tick,'kalshi_event':m['event_ticker'],'source_pages':pages,'listing_complete':complete,'yes_bid':yb,'yes_ask':ya,'no_bid':nb,'no_ask':na,'yes_ask_size':ys,'no_ask_size':ns if yb is not None and na is not None and abs(na-(1-yb))<1e-8 else None,'yes_model_p':p,'no_model_p':1-p if p is not None else None,'yes_penalty_p':p_penalty,'no_penalty_p':1-p_penalty if p_penalty is not None else None,'yes_boost_p':p_boost,'no_boost_p':1-p_boost if p_boost is not None else None,'recent_flags':flags,'market_eligible':ident is not None,'unavailable_reason':None if ident else 'native_semantics_or_terms_unverified','native_market':m,'rules_primary':m.get('rules_primary'),'rules_secondary':m.get('rules_secondary'),'home_prior_games':hn,'away_prior_games':an,'rest_input':'unavailable','history_source':'prospective_receipts_only'})
                    seen.add(tick);issued+=1
                results.append({'event_id':e['event_id'],'series':s,'listed':len(markets),'complete':complete})
            except (OSError,ValueError,KeyError,TypeError) as exc: results.append({'event_id':e['event_id'],'series':s,'error':type(exc).__name__})
    append('runs.jsonl',{'at':stamp(t),'type':'capture','results':results,'new_forecasts':issued});print(json.dumps({'new_forecasts':issued,'attempts':results}))

def grade():
    done={r['ticker'] for r in read('grades.jsonl')};n=0
    last={r['ticker']:r['at'] for r in read('grade_attempts.jsonl')}
    due=[r for r in read('forecasts.jsonl') if r['ticker'] not in done and FIRST<=dt.date.fromisoformat(r['game_date_pt'])<=LAST and now()>=parse(r['start_utc'])+dt.timedelta(hours=4)]
    due.sort(key=lambda r:(last.get(r['ticker'],''),r['ticker']))
    for r in due[:25]:
        state='unresolved'
        try:
            body,begin,end,digest=fetch(API+'markets/'+urllib.parse.quote(r['ticker'],safe=''));m=body.get('market',{})
            if m.get('ticker')==r['ticker'] and m.get('status') in ('finalized','settled') and m.get('result') in ('yes','no'):
                append('grades.jsonl',{'ticker':r['ticker'],'event_id':r['event_id'],'result':m['result'],'graded_at':end,'sha256':digest,'native_market':m});n+=1;state='settled'
        except (OSError,ValueError): state='request_error'
        append('grade_attempts.jsonl',{'ticker':r['ticker'],'at':stamp(now()),'state':state})
    print(json.dumps({'due':len(due),'new_grades':n}))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['inventory','capture','grade']);ap.add_argument('--day');a=ap.parse_args()
    with (HERE/'.watch.lock').open('a') as f:
        try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise SystemExit('watch already running')
        if a.mode=='inventory': inventory(dt.date.fromisoformat(a.day),one=True)
        elif a.mode=='capture': capture()
        else: grade()
