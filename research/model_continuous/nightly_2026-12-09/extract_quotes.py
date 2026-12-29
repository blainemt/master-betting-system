#!/usr/bin/env python3
"""Read-only indexed per-event Kalshi snapshot and pregame ESPN main-line extraction."""
import json,gzip,sqlite3,collections,datetime as dt
from pathlib import Path
R=Path('/workspace/master-betting');O=Path(__file__).resolve().parent
U=dt.timezone.utc
def parse(s):
 try:
  d=dt.datetime.fromisoformat(s.replace('Z','+00:00'));return d if d.tzinfo else None
 except (ValueError,AttributeError):return None
c=sqlite3.connect((R/'data/snapshots.db').resolve().as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row;c.execute('PRAGMA query_only=ON')
events=[e for e in json.loads((O/'events.json').read_text()) if '2026-12-04'<=e['date']<='2026-12-08'];out=[];main=[];counts=collections.Counter()
for i,e in enumerate(events):
 start=parse(e['start_utc']); cutoff=(start-dt.timedelta(minutes=60)).isoformat()
 qs=c.execute("select event_id,league,start_utc,series,ticker,market,line,floor_strike,yes_bid,yes_ask,no_bid,no_ask,yes_bid_size,yes_ask_size,no_bid_size,no_ask_size,raw_json,fetched_at from kalshi_ladder_snapshot where event_id=? and fetched_at<=? and series in ('KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL','KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLTEAMTOTAL') order by fetched_at desc",(e['event_id'],cutoff))
 seen=set()
 for q in qs:
  q=dict(q);f=parse(q['fetched_at']);st=parse(q['start_utc'])
  if not f or not st or st!=start:counts['start_mismatch_or_bad_time']+=1;continue
  for minutes in (60,180):
   if f>start-dt.timedelta(minutes=minutes):continue
   for side in ('yes','no'):
    key=(minutes,q['ticker'],side)
    if key in seen:continue
    bid=q[side+'_bid'];ask=q[side+'_ask'];size=q[side+'_ask_size']
    if side=='no' and size is None:size=q['yes_bid_size']
    if bid is None or ask is None or not (0<bid<=ask<1) or (size is not None and size<1):
     counts['invalid_side_quote_occurrences']+=1;continue
    seen.add(key)
    raw=json.loads(q['raw_json'] or '{}')
    out.append(dict(event_id=e['event_id'],sport=e['league'],date=e['date'],horizon=minutes,series=q['series'],ticker=q['ticker'],market=q['market'],line=q['line'],floor_strike=q['floor_strike'],side=side,ask=ask,bid=bid,ask_size=size,fetched_at=q['fetched_at'],start_utc=q['start_utc'],title=raw.get('title'),yes_sub_title=raw.get('yes_sub_title'),rules_primary=raw.get('rules_primary'),rules_secondary=raw.get('rules_secondary')))
 ref=c.execute("select source,market,selection,line,fetched_at from line_snapshot where league=? and event_id=? and fetched_at<=? and source='ESPN odds' and market in ('SPREAD','TOTAL','TEAM_TOTAL') and line is not null order by fetched_at",(e['league'],e['event_id'],cutoff))
 for r in ref:main.append(dict(event_id=e['event_id'],**dict(r)))
 if i%50==0:print('events',i,'/',len(events),'side-quotes',len(out),flush=True)
c.close()
# Reuse prior pass's saved extract, retain only event IDs still in the refreshed replay.
valid={e['event_id'] for e in json.loads((O/'events.json').read_text())}
prev=R/'research/nightly_deep_2026-12-04'
with gzip.open(prev/'quotes.json.gz','rt') as f: out.extend(x for x in json.load(f) if x['event_id'] in valid)
with gzip.open(prev/'main_quotes.json.gz','rt') as f: main.extend(x for x in json.load(f) if x['event_id'] in valid)
with gzip.open(O/'quotes.json.gz','wt') as f:json.dump(out,f,separators=(',',':'))
with gzip.open(O/'main_quotes.json.gz','wt') as f:json.dump(main,f,separators=(',',':'))
print(json.dumps(dict(events=len(events),selected_side_quotes=len(out),main_quote_rows=len(main),skips=counts),indent=2))
