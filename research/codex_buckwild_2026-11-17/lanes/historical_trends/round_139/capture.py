#!/usr/bin/env python3
"""GET-only, one-shot lopsided matchup Dec 1 pregame capture; no outcome fields are parsed."""
import collections, datetime as dt, gzip, hashlib, importlib.util, json, math, re, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
TARGET=dt.date(2026,12,1)
BASE='https://api.elections.kalshi.com/trade-api/v2/'
spec=importlib.util.spec_from_file_location('selector', P.parents[2]/'round_223'/'selector.py')
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)
def now(): return dt.datetime.now(dt.timezone.utc)
def capture(label,url):
    start=now(); rec={'label':label,'url':url,'start_utc':start.isoformat(),'monotonic_start_ns':time.monotonic_ns()}
    try:
        request=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'},method='GET')
        with urllib.request.urlopen(request,timeout=20) as response:
            raw=response.read(16*1024*1024+1); rec['http_status']=response.status
        if len(raw)>16*1024*1024: raise ValueError('response exceeds limit')
        rec['sha256']=hashlib.sha256(raw).hexdigest(); rec['bytes']=len(raw)
        with gzip.open(P/(label+'.json.gz'),'xb') as f: f.write(raw)
        return rec,json.loads(raw)
    except Exception as e:
        rec['error']=f'{type(e).__name__}: {str(e)[:180]}'
        return rec,None
    finally:
        rec['end_utc']=now().isoformat(); rec['monotonic_end_ns']=time.monotonic_ns(); receipts.append(rec)
def events(series):
    out=[]; cursor=''; seen=set()
    for i in range(20):
        query={'series_ticker':series,'status':'open','with_nested_markets':'true','limit':200}
        if cursor: query['cursor']=cursor
        rec,data=capture(series+'_'+str(i),BASE+'events?'+urllib.parse.urlencode(query))
        if data is None or not isinstance(data.get('events'),list): return None
        out+=data['events']; cursor=data.get('cursor') or ''
        if not cursor:return out
        if cursor in seen:return None
        seen.add(cursor)
    return None
def price(m,side):
    try:
        val=m.get(side+'_dollars')
        return float(val) if val is not None else float(m[side])/100
    except (KeyError,TypeError,ValueError):return float('nan')
def quote(m):
    y=price(m,'yes_ask'); n=price(m,'no_ask'); bid=price(m,'yes_bid')
    if not all(math.isfinite(z) for z in (y,n,bid)) or not(0<bid<=y<1 and 0<n<1 and y+n>=1-1e-9):return None
    if m.get('status') not in ('active','open'):return None
    return {'yes_ask':y,'no_ask':n,'yes_bid':bid,'yes_ask_size':m.get('yes_ask_size_fp',m.get('yes_ask_size')),'no_ask_size':m.get('no_ask_size_fp',m.get('no_ask_size'))}
def shift(p,x):return 1/(1+math.exp(-(math.log(p/(1-p))+x)))
def select(schedule, games, totals, cutoff):
    cnt=collections.Counter(); output=[]
    es=s.schedule(schedule,TARGET); gm=s.event_map(games,'KXNCAAMBGAME',TARGET); tm=s.event_map(totals,'KXNCAAMBTOTAL',TARGET)
    cnt.update(schedule_pregame=len(es),game_events=len(gm),total_events=len(tm),matched_suffixes=len(gm.keys()&tm.keys()))
    used=set()
    for key in sorted(gm.keys()&tm.keys()):
        try:
            gr=s.rows(gm[key]); names=list(gr)
            if len(names)!=2:raise ValueError('game_two_valid_teams')
            hits=[e for e in es if s.same_teams(names,e['teams'])]
            if len(hits)!=1:raise ValueError('schedule_identity')
            g=hits[0]
            if g['id'] in used:raise ValueError('duplicate_game')
            if (g['start']-cutoff).total_seconds()<95*60:raise ValueError('start_buffer')
            favorite=max(x['ask'] for x in gr.values())
            if not .80 <= favorite <= .99:raise ValueError('favorite_outside_band')
            possibilities=[]; event=tm[key]; prefix=event['event_ticker']+'-'
            for m in event.get('markets',[]):
                tick=m.get('ticker',''); sub=m.get('yes_sub_title','')
                # Only explicit Over half-point settlement is admissible; never infer it from an event title.
                match=re.fullmatch(r'\s*[Oo]ver\s+(\d+\.5)\s*(?:points?)?\s*',sub)
                q=quote(m)
                if not(match and q and tick.startswith(prefix) and m.get('event_ticker',event['event_ticker'])==event['event_ticker']):continue
                possibilities.append((abs(q['yes_ask']-.5),tick,m,q,match.group(1)))
            if not possibilities:raise ValueError('no_explicit_over_half_point_and_valid_two_sided_quote')
            _,ticker,m,q,line=min(possibilities,key=lambda z:(z[0],z[1])); used.add(g['id'])
            p=q['yes_ask']/(q['yes_ask']+q['no_ask'])
            output.append({'event_suffix':key,'game_id':g['id'],'start_utc':g['start'].isoformat(),'game_quotes':gr,'favorite_yes_ask':favorite,'ticker':ticker,'subtitle':m['yes_sub_title'],'threshold':line,'quote':q,'q':p,'forecast_plus':shift(p,.1),'forecast_minus':shift(p,-.1),'raw_yes_ask':q['yes_ask'],'rules_primary':m.get('rules_primary'),'rules_secondary':m.get('rules_secondary'),'settlement_authentication':'PENDING'})
        except (ValueError,KeyError,TypeError) as e:cnt['excluded_'+str(e)]+=1
    cnt['captured_candidates']=len(output)
    return output,dict(cnt)
receipts=[]
if __name__=='__main__':
    if (P/'capture_summary.json').exists(): raise SystemExit('capture already attempted; no retries')
    start=now(); schedule_url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':'20261201','limit':1000,'groups':50})
    _,sd=capture('schedule',schedule_url); games=events('KXNCAAMBGAME'); totals=events('KXNCAAMBTOTAL'); cutoff=now()
    result={'target_et':str(TARGET),'start_utc':start.isoformat(),'cutoff_utc':cutoff.isoformat(),'receipts':receipts,'capture_complete':False,'counts':{},'candidates':[]}
    if sd is not None and games is not None and totals is not None and isinstance(sd.get('events'),list):
        try:
            result['candidates'],result['counts']=select(sd['events'],games,totals,cutoff); result['capture_complete']=True
        except (ValueError,KeyError,TypeError) as e:result['selection_error']=str(e)
    (P/'capture_summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'capture_complete':result['capture_complete'],'counts':result['counts'],'errors':[r['error'] for r in receipts if 'error' in r],'selection_error':result.get('selection_error')}))
