#!/usr/bin/env python3
"""Independent fixed-receipt checks for the one selected team, without settlement."""
import base64,datetime as dt,gzip,hashlib,json
from pathlib import Path
P=Path(__file__).resolve().parent
D=json.load(gzip.open(P/'receipt.json.gz','rt'));C=json.loads((P/'cohort.json').read_text())
assert C['receipt_sha256']==hashlib.sha256((P/'receipt.json.gz').read_bytes()).hexdigest()
all_bodies=[]
for r in D['receipts']:
 raw=base64.b64decode(r['body_b64'],validate=True);assert hashlib.sha256(raw).hexdigest()==r['sha256'];all_bodies.append((r,json.loads(raw)))
assert len(all_bodies)==21 and D['pagination_complete'] and not D['errors']
cal={r['url'].split('dates=')[1].split('&')[0]:b for r,b in all_bodies if 'scoreboard?' in r['url']}
assert set(cal)=={'20261128','20261129','20261130','20261201'}
def has_hou(b,finished):
 return [e for e in b['events'] if any(x['team']['abbreviation']=='HOU' for x in e['competitions'][0]['competitors']) and (not finished or e['status']['type']['completed'] is True)]
assert len(has_hou(cal['20261128'],True))==1 and len(has_hou(cal['20261129'],True))==0 and len(has_hou(cal['20261130'],True))==1
match=[e for e in has_hou(cal['20261201'],False) if e['id']=='401910072'];assert len(match)==1 and match[0]['status']['type']['state']=='pre'
comp=match[0]['competitions'][0];team={x['homeAway']:x['team'] for x in comp['competitors']}
assert team['home']['abbreviation']=='HOU' and team['away']['abbreviation']=='TOR' and team['home']['location']=='Houston'
events=[e for r,b in all_bodies if '/events?' in r['url'] for e in b['events'] if e['event_ticker']=='KXNBAGAME-26DEC01TORHOU']
assert len(events)==1
markets=[x for x in events[0]['markets'] if x['ticker']=='KXNBAGAME-26DEC01TORHOU-HOU'];assert len(markets)==1
m=markets[0];assert m['title']=='Houston wins' and m['yes_sub_title']=='Houston' and m['rules_primary'].startswith('If Houston wins the Toronto vs Houston')
books=[(r,b) for r,b in all_bodies if '/KXNBAGAME-26DEC01TORHOU-HOU/orderbook?' in r['url']];assert len(books)==1
r,b=books[0];f=dt.datetime.fromisoformat
assert f(r['end_utc']) < f(match[0]['date'].replace('Z','+00:00'))-dt.timedelta(minutes=60)
assert len(C['rows'])==4 and {(x['factor'],x['direction']) for x in C['rows']}=={('A','YES'),('A','NO'),('B','YES'),('B','NO')}
for row in C['rows']:
 side='no_dollars' if row['direction']=='YES' else 'yes_dollars';bid,size=map(float,b['orderbook_fp'][side][0]);assert abs(row['ask']-(1-bid))<1e-9 and row['depth']==size and size>=1
 assert row['book_sha256']==r['sha256'] and row['team']=='HOU' and abs(row['fee_proxy']-.07*row['ask']*(1-row['ask']))<1e-12
out={'verified':True,'response_hashes_checked':len(all_bodies),'schedule_games':8,'matched_games_per_enroller':C['counts']['matched_games'],'unique_ticker':1,'unique_games':1,'enrollment_rows':len(C['rows']),'checks':'exact response bytes, Houston schedule, venue identity, market wording, pregame time, opposite-side bid/depth, fee proxy; no independent full-slate exclusion audit or execution proof'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
