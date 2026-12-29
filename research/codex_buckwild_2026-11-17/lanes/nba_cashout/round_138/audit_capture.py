#!/usr/bin/env python3
"""Audit raw baseline receipt hashes, roster coverage, and combo book visibility."""
import base64,datetime as dt,gzip,hashlib,json
from pathlib import Path
R=Path(__file__).resolve().parent
roster=json.loads((R/'forward_roster.json').read_text())
results={}
for sport in ('NBA','NFL'):
 rows=roster['candidates'][sport]; combos={x['ticker'] for x in rows}; tickers=set(combos)
 for row in rows:tickers.update(x['ticker'] for x in row['legs'])
 cap=json.loads(gzip.decompress((R/f'capture_baseline_{sport.lower()}.json.gz').read_bytes()))
 reads=cap['reads']; got={(x['ticker'],x['endpoint']) for x in reads}
 expected={(t,e) for t in tickers for e in ('market','/orderbook')}
 books={}; ok=True; times=[]; statuses=[]
 for x in reads:
  r=x['response']; raw=base64.b64decode(r['body_base64'],validate=True)
  ok &= hashlib.sha256(raw).hexdigest()==r['sha256']
  times.extend(dt.datetime.fromisoformat(r[k]) for k in ('started_utc','ended_utc'))
  statuses.append(r['http_status'])
  if x['endpoint']=='/orderbook' and x['ticker'] in combos:books[x['ticker']]=json.loads(raw)['orderbook_fp']
 skew=(max(times)-min(times)).total_seconds()
 earliest=min(dt.datetime.fromisoformat(t.replace('Z','+00:00')) for row in rows for t in row['leg_start_utc'].values())
 results[sport]={'candidate_count':len(combos),'expected_reads':len(expected),'observed_reads':len(reads),'unique_complete':got==expected and len(reads)==len(expected),'all_hashes_ok':bool(ok),'http_200':sum(x==200 for x in statuses),'skew_seconds':skew,'skew_matches_capture':abs(skew-cap['whole_set_skew_seconds'])<1e-8,'within_ten_seconds':skew<=10,'all_completed_before_first_start':max(times)<earliest,'combo_yes_book_empty':sum(not b.get('yes_dollars') for b in books.values()),'combo_no_book_empty':sum(not b.get('no_dollars') for b in books.values()),'raw_combo_books':len(books),'qualified_price_ceiling':0,'reason':'no displayed combo YES bid; NBA whole-set skew also exceeds 10s; void/settlement rule implication remains unverified'}
 if not results[sport]['unique_complete'] or not ok or len(books)!=len(combos): raise ValueError('audit mismatch')
out={'audit':results,'limitations':'Hash and local clock checks do not authenticate source, market freshness, depth semantics, fill, settlement rules or results.'}
with (R/'capture_audit.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(results,sort_keys=True))
