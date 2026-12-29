#!/usr/bin/env python3
"""Independently audit only R139's preserved pregame receipts; never load outcomes."""
import datetime as dt
import gzip
import hashlib
import json
import math
import re
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from zoneinfo import ZoneInfo

P = Path(__file__).resolve().parent
D = P.parent / 'round_139'
d = json.loads((D / 'capture_summary.json').read_text())
def norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())
def parse(s):
    t=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
    if t.tzinfo is None: raise ValueError('naive time')
    return t
def price(m):
    return float(m['yes_ask_dollars']) if m.get('yes_ask_dollars') is not None else float(m['yes_ask'])/100

bodies = {}
receipts = {}
for rec in d['receipts']:
    file=rec['file']
    if Path(file).name != file: raise ValueError('bad receipt path')
    raw=gzip.decompress((D/file).read_bytes())
    if rec['http_status'] != 200 or len(raw) != rec['bytes'] or hashlib.sha256(raw).hexdigest() != rec['sha256']:
        raise ValueError('bad receipt integrity: '+file)
    if parse(rec['start_utc']) > parse(rec['end_utc']): raise ValueError('bad receipt chronology')
    bodies[file]=json.loads(raw);receipts[file]=rec

# Exactly these archived GETs were saved; check pagination ends and series identity.
schedule=bodies['receipt_000.json.gz']['events']
games=bodies['receipt_001.json.gz']; totals=bodies['receipt_002.json.gz']
for file, series in [('receipt_001.json.gz','KXNCAAMBGAME'),('receipt_002.json.gz','KXNCAAMBTOTAL')]:
    u=urlsplit(receipts[file]['url']); q=parse_qs(u.query)
    if u.scheme!='https' or u.hostname!='api.elections.kalshi.com' or u.path!='/trade-api/v2/events' or q.get('series_ticker')!=[series] or q.get('status')!=['open'] or q.get('with_nested_markets')!=['true'] or q.get('cursor') or bodies[file].get('cursor'):
        raise ValueError('listing provenance or pagination')
u=urlsplit(receipts['receipt_000.json.gz']['url']);q=parse_qs(u.query)
if u.hostname!='site.api.espn.com' or q.get('dates')!=['20261201'] or q.get('limit')!=['1000'] or q.get('groups')!=['50']:
    raise ValueError('schedule URL')

def match_teams(e, keys):
    cs=e.get('competitions',[])
    if len(cs)!=1 or len(cs[0].get('competitors',[]))!=2: return False
    names=[]
    for c in cs[0]['competitors']:
        t=c['team'];names.append({norm(t.get(k,'')) for k in ('location','shortDisplayName','abbreviation')})
    a,b=map(norm,keys)
    return (a in names[0] and b in names[1]) or (a in names[1] and b in names[0])

def candidates(ev):
    out=[]
    for m in ev['markets']:
        try:
            ticker=m['ticker']; ask=price(m)
            valid=(m.get('status') in ('active','open') and re.fullmatch(r'\s*[Oo]ver\s+\d+\.5\s*(?:points?)?\s*',m.get('yes_sub_title','')) and math.isfinite(ask) and 0<ask<1 and ticker.startswith(ev['event_ticker']+'-') and m.get('event_ticker',ev['event_ticker'])==ev['event_ticker'])
            if valid: out.append((abs(ask-.5),ticker,ask,m))
        except (KeyError, TypeError, ValueError): pass
    return sorted(out,key=lambda z:(z[0],z[1]))

rows=[]
for x in d['selected']:
    suffix=x['event_suffix']
    g=[v for v in games['events'] if v['event_ticker']=='KXNCAAMBGAME-'+suffix]
    t=[v for v in totals['events'] if v['event_ticker']=='KXNCAAMBTOTAL-'+suffix]
    e=[v for v in schedule if str(v.get('id'))==str(x['game_id'])]
    checks={}
    checks['unique_schedule_id']=len(e)==1
    checks['unique_native_events']=len(g)==len(t)==1
    if not (checks['unique_schedule_id'] and checks['unique_native_events']):
        rows.append({'ticker':x['ticker'],'checks':checks});continue
    e=e[0];g=g[0];t=t[0]
    cs=e['competitions']; competitors=cs[0]['competitors'] if len(cs)==1 else []
    matching=[v for v in schedule if v.get('status',{}).get('type',{}).get('state')=='pre' and match_teams(v,x['team_keys']) and parse(v['date']).astimezone(ZoneInfo('America/New_York')).date()==dt.date(2026,12,1)]
    checks['schedule_pre_exact_start']=(e.get('status',{}).get('type',{}).get('state')=='pre' and parse(e['date'])==parse(x['start_utc']))
    checks['team_pair_unique_in_pregame_schedule']=(len(matching)==1 and str(matching[0]['id'])==x['game_id'])
    checks['scheduled_by_18_et']=(parse(x['start_utc']).astimezone(ZoneInfo('America/New_York')).time()<=dt.time(18))
    win=[m for m in g['markets'] if m.get('status') in ('active','open')]
    checks['two_active_winner_team_names']=(len(win)==2 and {norm(m.get('yes_sub_title','')) for m in win}==set(x['team_keys']) and match_teams(e,[m.get('yes_sub_title','') for m in win]))
    eligible=candidates(t)
    checks['selected_closest_listing_rung']=bool(eligible and eligible[0][1]==x['ticker'] and abs(eligible[0][2]-x['listing_yes_ask'])<1e-9)
    selected=[v for v in t['markets'] if v.get('ticker')==x['ticker']]
    checks['exact_rung_subtitle_rules']=(len(selected)==1 and selected[0].get('yes_sub_title')==x['subtitle'] and all(isinstance(x.get(k),str) and x[k] and selected[0].get(k)==x[k] for k in ('rules_primary','rules_secondary')))
    rec=receipts[x['book_receipt_file']]; u=urlsplit(rec['url']);q=parse_qs(u.query)
    checks['book_url_ticker_and_receipt_time']=(u.scheme=='https' and u.hostname=='api.elections.kalshi.com' and u.path=='/trade-api/v2/markets/'+x['ticker']+'/orderbook' and q.get('depth')==['1'] and rec['end_utc']==x['book_end_utc'])
    end=parse(rec['end_utc']); listing_end=parse(receipts['receipt_002.json.gz']['end_utc'])
    checks['book_after_listing_within_10min']=0<=(end-listing_end).total_seconds()<=600
    checks['at_least_95min_before_tip']=(parse(x['start_utc'])-end).total_seconds()>=95*60
    try:
        book=bodies[x['book_receipt_file']]['orderbook_fp']
        nb,ns=max((float(a),float(b)) for a,b in book['no_dollars']);yb,ys=max((float(a),float(b)) for a,b in book['yes_dollars'])
        checks['both_sized_and_prices_match']=ns>=1 and ys>=1 and all(abs(a-b)<1e-9 for a,b in [(1-nb,x['yes_ask']),(1-yb,x['no_ask']),(ns,x['yes_ask_size']),(ys,x['no_ask_size'])]) and 0<1-nb<1 and 0<1-yb<1 and 2-nb-yb>=1-1e-9
    except (KeyError,TypeError,ValueError): checks['both_sized_and_prices_match']=False
    rows.append({'ticker':x['ticker'],'game_id':x['game_id'],'checks':checks,'listing_rungs_eligible':len(eligible),'buffer_minutes':round((parse(x['start_utc'])-end).total_seconds()/60,3)})
result={'receipts_verified':len(receipts),'listing_pages_complete':True,'n_games':len(rows),'all_checks_pass':all(all(r['checks'].values()) for r in rows),'games':rows,'limitations':['Receipt metadata and quote capture authenticity not independently verified','The preserved event suffix and matching team names support identity, not a unique venue settlement or execution','No outcome, actual start, depth persistence or settlement access','No external source completeness or independent confirmation of venue mapping']}
print(json.dumps(result,indent=2,allow_nan=False))
