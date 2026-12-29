#!/usr/bin/env python3
import base64,datetime as dt,gzip,hashlib,json,math,urllib.parse
from pathlib import Path
P=Path(__file__).resolve().parent
raw=(P/'receipt.json.gz').read_bytes();data=json.loads(gzip.decompress(raw));cohort=json.loads((P/'cohort.json').read_text());decoded={}
assert hashlib.sha256(raw).hexdigest()==cohort['receipt_sha256']
assert data['protocol_sha256']==hashlib.sha256((P/'PREREG.md').read_bytes()).hexdigest()
assert data['collector_sha256']==hashlib.sha256((P/'capture.py').read_bytes()).hexdigest()
for r in data['receipts']:
 b=base64.b64decode(r['body_b64'],validate=True);assert hashlib.sha256(b).hexdigest()==r['sha256'];decoded[r['url']]=(r,json.loads(b))
assert len(decoded)==len(data['receipts']) and not data['errors'] and data['pagination_complete']
def timestamp(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
by_summary={urllib.parse.parse_qs(urllib.parse.urlparse(u).query)['event'][0]:b for u,(r,b) in decoded.items() if '/summary?' in u}
by_books={u.split('/markets/')[1].split('/orderbook')[0]:(r,b) for u,(r,b) in decoded.items() if '/orderbook?' in u}
markets={m['ticker']:m for u,(r,b) in decoded.items() if '/events?' in u for e in b['events'] for m in e.get('markets',[])}
for row in cohort['rows']:
 for side in ('away','home'):
  w=row['workload'][side];team=[x for x in by_summary[w['previous_game_id']]['boxscore']['players'] if str(x['team']['id'])==w['team_id']];assert len(team)==1
  s=team[0]['statistics'][0];i=s['names'].index('MIN');v={str(x['athlete']['id']):x['stats'][i] for x in s['athletes'] if x.get('starter') is True};assert len(v)==5
  assert {x['athlete_id']:x['source_minutes'] for x in w['starters']}==v
  def minute(x):
   if ':' in x:
    m,sec=map(int,x.split(':'));return m+sec/60
   return float(x)
  assert math.isclose(sum(minute(x) for x in v.values()),w['starter_minutes'])
 a=row['workload']['away']['starter_minutes'];h=row['workload']['home']['starter_minutes']
 assert row['flags']=={'A':max(a,h)>=170,'B':min(a,h)<=145,'C':min(a,h)>=165}
 m=row['market'];market=markets[m['ticker']];r,b=by_books[m['ticker']]
 assert market['floor_strike']==m['threshold'] and market['rules_primary']==m['rules_primary'] and market['rules_secondary']==m['rules_secondary']
 assert timestamp(r['end_utc'])<=timestamp(row['start_utc'])-dt.timedelta(hours=1)
 for n,ask,depth in [('no_dollars','yes_ask','yes_depth'),('yes_dollars','no_ask','no_depth')]:
  levels=[(float(x),float(y)) for x,y in b['orderbook_fp'][n] if 0<float(x)<1 and float(y)>0];price=max(x for x,y in levels)
  assert math.isclose(1-price,m[ask]) and math.isclose(sum(y for x,y in levels if x==price),m[depth]) and m[depth]>=1
 assert math.isclose(row['midpoint'],(m['yes_ask']+1-m['no_ask'])/2)
 assert math.isclose(row['forecast_minus'],max(.01,min(.99,row['midpoint']-.03))) and math.isclose(row['forecast_plus'],max(.01,min(.99,row['midpoint']+.03)))
tr=json.loads((P/'terms_receipt.json').read_text());assert tr['pdf_sha256']==hashlib.sha256((P/'BASKETBALLTOTALS.pdf').read_bytes()).hexdigest();assert hashlib.sha256(base64.b64decode(tr['body_b64'])).hexdigest()==tr['sha256'];assert json.loads(base64.b64decode(tr['body_b64']))['series']['contract_terms_url']==tr['pdf_url']
out={'receipt_bodies_verified':len(decoded),'selected_games_verified':len(cohort['rows']),'verified':'hashes, starters, feature flags, selected book asks/depth, timing, formulas and terms link','not_independently_verified':'all excluded or eligible rungs, argmin selection, schedule-to-prior-game identities, contemporaneous terms version, fills and eventual settlement'}
with (P/'verification.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')
print(json.dumps(out))
