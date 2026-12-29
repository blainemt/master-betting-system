#!/usr/bin/env python3
"""Independent arithmetic and receipt audit; does not access any outcomes."""
import base64,datetime as dt,gzip,hashlib,json
from pathlib import Path
P=Path(__file__).resolve().parent
source=P/'capture_2026-12-01.json.gz';cohort=P/'frozen_cohort_2026-12-01.json'
a=json.load(gzip.open(source,'rt'));c=json.loads(cohort.read_text());assert hashlib.sha256(source.read_bytes()).hexdigest()==c['source_sha256']
books={};hashes=0
for r in a['receipts']:
 raw=base64.b64decode(r['raw_base64'],validate=True);assert hashlib.sha256(raw).hexdigest()==r['sha256'];hashes+=1
 if '/orderbooks?' in r['url']:
  for book in json.loads(raw)['orderbooks']:books[book['ticker']]=(book,r)
assert len({(r['game_id'],r['series']) for r in c['rows']})==len(c['rows'])
for row in c['rows']:
 b,receipt=books[row['ticker']];fp=b['orderbook_fp']
 for bookside,askkey,sizekey in (('no_dollars','yes_ask','yes_ask_size'),('yes_dollars','no_ask','no_ask_size')):
  levels=[(float(p),float(q)) for p,q in fp[bookside] if 0<float(p)<1 and float(q)>0]
  top=max(p for p,_ in levels);size=sum(q for p,q in levels if p==top)
  assert abs(1-top-row[askkey])<1e-8 and abs(size-row[sizekey])<1e-8 and size>=1
 assert row['book_sha256']==receipt['sha256']
 parse=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
 assert (parse(row['start_utc'])-parse(row['book_end_utc'])).total_seconds()>=3600
out={'raw_receipts_hash_verified':hashes,'selected_contracts_checked':len(c['rows']),'unique_game_market_pairs':True,'two_asks_and_sizes_checked':True,'one_hour_prestart_checked':True,'limitations':'Does not independently reconstruct complete candidate selection, independently verify event identities or authenticate rules, actual fills or future settlement.'}
with (P/'verification.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(out))
