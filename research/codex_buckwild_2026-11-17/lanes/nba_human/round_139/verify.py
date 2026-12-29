#!/usr/bin/env python3
"""Independently inspect each enrolled row against retained raw sources."""
import base64,datetime as dt,gzip,hashlib,json
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent;C=json.loads((P/'cohort_v2.json').read_text());D=json.load(gzip.open(P/'receipt.json.gz','rt'));PT=ZoneInfo('America/Los_Angeles')
assert C['receipt_sha256']==hashlib.sha256((P/'receipt.json.gz').read_bytes()).hexdigest()
records=[]
for r in D['receipts']:
 raw=base64.b64decode(r['body_b64'],validate=True);assert hashlib.sha256(raw).hexdigest()==r['sha256'];records.append((r,json.loads(raw)))
assert len(records)==21 and D['pagination_complete'] and not D['errors']
cal={r['url'].split('dates=')[1].split('&')[0]:b for r,b in records if 'scoreboard?' in r['url']}
events=[e for r,b in records if '/events?' in r['url'] for e in b['events']]
parse=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
for row in C['rows']:
 game=next(e for e in cal['20261201']['events'] if str(e['id'])==row['espn_game_id']); assert game['status']['type']['state']=='pre'
 loc=next(t['team']['location'] for t in game['competitions'][0]['competitors'] if t['team']['location']==row['subtitle'])
 previous=[]
 for day in ('20261128','20261129','20261130'):
  for e in cal[day]['events']:
   if parse(e['date']).astimezone(PT).date() not in {dt.date(2026,11,i) for i in (28,29,30)}:continue
   c=e['competitions'][0]['competitors'];here=[t for t in c if t['team']['location']==loc]
   if here:previous.append((parse(e['date']),e,here[0],next(t for t in c if t is not here[0])))
 previous.sort(key=lambda x:x[0],reverse=True);_,e,side,other=previous[0]
 assert str(e['id'])==row['previous_game_id'] and e['status']['type']['name']=='STATUS_FINAL'
 margin=int(side['score'])-int(other['score']); assert margin==row['previous_margin'] and e['status']['period']==row['previous_period']
 assert (row['factor']=='A' and e['status']['period']>4) or (row['factor']=='B' and margin>=15) or (row['factor']=='C' and margin<=-15)
 market=next(m for ev in events for m in ev.get('markets',[]) if m['ticker']==row['ticker']);assert market['title']==loc+' wins' and market['yes_sub_title']==loc and 'official final result' in market['rules_secondary']
 r,b=next((r,b) for r,b in records if '/'+row['ticker']+'/orderbook?' in r['url']);assert parse(r['end_utc'])<=parse(game['date'])-dt.timedelta(hours=1)
 field='no_dollars' if row['direction']=='YES' else 'yes_dollars';levels=[(float(v[0]),float(v[1])) for v in b['orderbook_fp'][field]];bid=max(p for p,s in levels);depth=sum(s for p,s in levels if p==bid)
 assert abs(row['ask']-(1-bid))<1e-9 and row['depth']==depth and depth>=1 and row['book_sha256']==r['sha256']
 assert abs(row['fee_proxy']-.07*row['ask']*(1-row['ask']))<1e-12
out={'verified':True,'response_hashes_checked':len(records),'checked_rows':len(C['rows']),'unique_games':len({r['espn_game_id'] for r in C['rows']}),'unique_markets':len({r['ticker'] for r in C['rows']}),'checks':'Source bytes, each enrolled team latest previous game, margin, period, winner terms, pregame time, best opposite bid/depth and fee. Does not independently audit exclusions, true execution, clock synchronization or later settlement.'}
with (P/'verification.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')
print(json.dumps(out))
