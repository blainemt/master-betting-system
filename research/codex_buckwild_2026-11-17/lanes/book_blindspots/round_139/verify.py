#!/usr/bin/env python3
"""Check retained hashes, native membership, schedule identity and pair arithmetic."""
import base64, collections, datetime as dt, gzip, hashlib, importlib.util, json, math
from pathlib import Path
P=Path(__file__).resolve().parent
sha=lambda b: hashlib.sha256(b).hexdigest()
r=json.load(gzip.open(P/'receipt.json.gz','rt')); d=json.loads((P/'capture.json').read_text())
S=P.parents[2]/'round_223'/'selector.py'
spec=importlib.util.spec_from_file_location('selector',S); s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)
assert r['protocol_sha256']==sha((P/'PREREG.md').read_bytes())
assert r['code_sha256']==sha((P/'capture.py').read_bytes())
assert r['selector_sha256']==sha(S.read_bytes())
assert d['receipt_sha256']==sha((P/'receipt.json.gz').read_bytes())
reads=r['reads']; sched=reads[0]['sanitized_pregame_events']; games=s.schedule(sched,dt.date(2026,12,1)); lookup={g['id']:g for g in games}
assert len(lookup)==len(games)
events={}; pagecounts=collections.Counter(); final=dt.datetime.fromisoformat(reads[-1]['end'])
for read in reads[1:]:
 raw=base64.b64decode(read['body_b64'],validate=True);assert sha(raw)==read['sha256'] and read['status']==200
 body=json.loads(raw);series=read['url'].split('series_ticker=')[1].split('&')[0];pagecounts[series]+=1
 for ev in body['events']:
  if ev.get('event_ticker','').startswith(series+'-26DEC01'):
   assert ev['event_ticker'] not in events;events[ev['event_ticker']]=ev
 assert not body.get('cursor'), 'verification expects a complete single-page series'

fee=lambda p:.07*p*(1-p)
seen=set()
for row in d['pairs']:
 ev=events[row['event']]; markets={m['ticker']:m for m in ev['markets']}
 low,hi=row['lower'],row['higher']; l=markets[low['ticker']];h=markets[hi['ticker']]
 assert low['strike']<hi['strike'] and low['key']==hi['key']
 assert low['primary']==hi['primary'] and low['secondary']==hi['secondary']
 for saved,raw in ((low,l),(hi,h)):
  assert abs(float(raw['floor_strike'])-saved['strike'])<1e-9
  assert abs(float(raw['yes_bid_dollars'])-saved['yes_bid'])<1e-9 and abs(float(raw['yes_ask_dollars'])-saved['yes_ask'])<1e-9
  assert saved['ticker'] not in seen;seen.add(saved['ticker'])
 for side,a,b in [('A',low['yes_ask'],1-hi['yes_bid']),('B',hi['yes_ask'],1-low['yes_bid'])]:
  cost=a+b+fee(a)+fee(b);stress=1-(a+.01+b+.01+fee(a+.01)+fee(b+.01))
  assert abs(row[side]['cost']-cost)<1e-10 and abs(row[side]['margin']-(1-cost))<1e-10
  assert row[side]['stress_margin'] is not None and abs(row[side]['stress_margin']-stress)<1e-10
 suffix=row['event'].split('-',1)[1]; winner=events['KXNCAAMBGAME-'+suffix]; names=list(s.rows(winner)); game=lookup[row['game_id']]
 assert len(names)==2 and s.same_teams(names,game['teams'])
 assert len([g for g in games if s.same_teams(names,g['teams'])])==1
 assert (game['start']-final).total_seconds()>=95*60
assert len(d['pairs'])==d['counts']['pairs']
o={'all_checks_pass':True,'pairs_checked':len(d['pairs']),'games_checked':len(set(x['game_id'] for x in d['pairs'])),'series_pages':dict(pagecounts),'last_response_utc':reads[-1]['end'],'checks':'hashes, recorded market membership and prices, rules fields, nonreused ticker, arithmetic, unique schedule aliases, pregame and 95-minute cutoff; single-page cursor completion', 'limitations':'Same source and selector as capture; schedule raw is intentionally not retained. Does not independently reconstruct selection completeness, legal rules, timestamps at exchange, depth, fills or settlement.'}
(P/'verification.json').write_text(json.dumps(o,indent=2,sort_keys=True)+'\n');print(json.dumps(o))
