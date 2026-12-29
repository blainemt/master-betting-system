#!/usr/bin/env python3
"""One-shot, public-GET-only preregistered NCAAB price snapshot."""
import base64, collections, datetime as dt, gzip, hashlib, importlib.util, json, math, re, sys, urllib.parse
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r223selector',HERE.parent/'round_223'/'selector.py')
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
DATE=dt.date(2026,12,3)
SERIES=('KXNCAAMBTOTAL','KXNCAAMBGAME')

def write_once(p,obj):
    with p.open('x') as f:json.dump(obj,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')

def ladder(event):
    rows=[];seen=set()
    if not isinstance(event.get('markets'),list):raise ValueError('missing nested markets')
    for m in event['markets']:
        if m.get('status') not in ('active','open'):continue
        tick=m.get('ticker','');sub=str(m.get('yes_sub_title','')).strip()
        if not tick.startswith(event['event_ticker']+'-') or m.get('event_ticker',event['event_ticker'])!=event['event_ticker']:raise ValueError('identity')
        # Exact explicit lower-bound direction only; reject uncertain contract semantics.
        match=re.fullmatch(r'(?:over\s+(\d+(?:\.\d+)?)\s+points|(\d+(?:\.\d+)?)\s*(?:or more|\+))',sub,re.I)
        if m.get('strike_type') != 'greater' or m.get('cap_strike') is not None:continue
        if not match:continue
        try:
            k=float(m['floor_strike']); shown=float(match.group(1) or match.group(2))
            bid=float(m['yes_bid_dollars']) if m.get('yes_bid_dollars') is not None else float(m['yes_bid'])/100
            ask=float(m['yes_ask_dollars']) if m.get('yes_ask_dollars') is not None else float(m['yes_ask'])/100
        except (KeyError,TypeError,ValueError):continue
        if k!=shown or not all(map(math.isfinite,(k,bid,ask))) or not 0<bid<=ask<1:continue
        if k in seen:raise ValueError('duplicate strike')
        seen.add(k)
        rows.append({'ticker':tick,'strike':k,'subtitle':sub,'bid':bid,'ask':ask,'mid':(bid+ask)/2,'yes_ask_size':m.get('yes_ask_size_fp',m.get('yes_ask_size')),'quote_time':m.get('last_updated_time',m.get('updated_time'))})
    return sorted(rows,key=lambda r:r['strike'])

def select(sd,totals,games,cutoff):
    schedule=s.schedule(sd,DATE);ts=s.event_map(totals,SERIES[0],DATE);gs=s.event_map(games,SERIES[1],DATE)
    c=collections.Counter(schedule_events=len(schedule),total_events=len(ts),full_events=len(gs),shared_events=len(ts.keys()&gs.keys()));out=[];used=set()
    for key in sorted(ts.keys()&gs.keys()):
        try:
            gr=s.rows(gs[key]); names=list(gr)
            if len(names)!=2:raise ValueError('two_valid_full_quotes_required')
            matches=[x for x in schedule if s.same_teams(names,x['teams'])]
            if len(matches)!=1:raise ValueError('unique_schedule_required')
            game=matches[0]
            if game['id'] in used:raise ValueError('duplicate_game')
            if (game['start']-cutoff).total_seconds()<95*60:raise ValueError('start_too_soon')
            rows=ladder(ts[key]); triples=[]
            for a,b,crow in zip(rows,rows[1:],rows[2:]):
                if 0<b['strike']-a['strike']<=15 and 0<crow['strike']-b['strike']<=15:triples.append((a,b,crow))
            if not triples:raise ValueError('no_valid_bracket')
            a,b,z=min(triples,key=lambda t:(abs(t[1]['ask']-.5),t[1]['strike'],t[1]['ticker']))
            p=((z['strike']-b['strike'])*a['mid']+(b['strike']-a['strike'])*z['mid'])/(z['strike']-a['strike'])
            p=max(.01,min(.99,p));used.add(game['id'])
            out.append({'event_suffix':key,'schedule_id':game['id'],'start':game['start'].isoformat(),'lower':a,'middle':b,'upper':z,'forecast':p,'ask':b['ask'],'gap':p-b['ask'],'candidate':p-b['ask']>=.05})
        except (ValueError,KeyError,TypeError) as e:c['excluded_'+str(e)]+=1
    c['selected_games']=len(out);return out,dict(c)

def capture():
    now=dt.datetime.now(dt.timezone.utc)
    write_once(HERE/'c_claim.json',{'at_utc':now.isoformat(),'target':str(DATE),'prereg_sha256':s.sha((HERE/'FUTURE_PREREG.md').read_bytes())})
    reads=[];errors=[];out=[];counts={}
    try:
        url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':DATE.strftime('%Y%m%d'),'limit':1000,'groups':50})
        r=s.get(url);reads.append(r);schedule=s.body(r)['events']
        inventories={}
        for series in SERIES:
            ev=[];cursor='';seen=set();done=False
            for _ in range(10):
                q={'series_ticker':series,'status':'open','with_nested_markets':'true','limit':200}
                if cursor:q['cursor']=cursor
                r=s.get(s.BASE+'events?'+urllib.parse.urlencode(q));reads.append(r);body=s.body(r)
                if not isinstance(body.get('events'),list):raise ValueError('missing events')
                ev.extend(body['events']);cursor=body.get('cursor') or ''
                if not cursor:done=True;break
                if cursor in seen:raise ValueError('cursor loop')
                seen.add(cursor)
            if not done:raise ValueError('incomplete pagination')
            inventories[series]=ev
        cutoff=dt.datetime.fromisoformat(reads[-1]['end'])
        out,counts=select(schedule,inventories[SERIES[0]],inventories[SERIES[1]],cutoff)
    except Exception as e:errors.append(f'{type(e).__name__}: {e}'[:300]);out=[];counts={}
    receipt={'reads':reads,'protocol_sha256':s.sha((HERE/'FUTURE_PREREG.md').read_bytes()),'code_sha256':s.sha((HERE/'capture_future.py').read_bytes()),'selector_sha256':s.sha((HERE.parent/'round_223'/'selector.py').read_bytes())}
    raw=json.dumps(receipt,separators=(',',':'),sort_keys=True).encode()
    with (HERE/'c_receipt.json.gz').open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(raw)
    summary={'target':str(DATE),'counts':counts,'selected':out,'errors':errors,'receipt_sha256':s.sha((HERE/'c_receipt.json.gz').read_bytes()),'status':'COVERAGE_FAILURE' if errors or not out else 'WAITING'}
    write_once(HERE/'c_cohort.json',summary)
    print(json.dumps({k:v for k,v in summary.items() if k!='selected'},sort_keys=True))

def worker():
    import time
    from zoneinfo import ZoneInfo
    pt=ZoneInfo('America/Los_Angeles')
    start=dt.datetime(2026,12,3,5,30,tzinfo=pt)
    end=dt.datetime(2026,12,3,5,45,tzinfo=pt)
    while True:
        now=dt.datetime.now(pt)
        if now>=end:
            write_once(HERE/'c_missed.json',{'observed_at':now.isoformat(),'reason':'registered window missed; no backfill'})
            return
        if now>=start:
            capture();return
        time.sleep(min(60,max(1,(start-now).total_seconds())))

if __name__=='__main__':worker()
