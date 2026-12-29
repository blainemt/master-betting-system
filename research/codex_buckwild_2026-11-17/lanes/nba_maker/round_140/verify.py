#!/usr/bin/env python3
"""Independently reconcile exact raw orderbook bytes and arithmetic; no outcomes."""
import base64,collections,decimal,gzip,hashlib,json,math,urllib.parse
from pathlib import Path
P=Path(__file__).resolve().parent
with gzip.open(P/'receipt.json.gz','rt') as f: data=json.load(f)
assert data['result']==json.loads((P/'cohort.json').read_text())
books=collections.defaultdict(list);hashes=0;receipt_times={}
for r in data['receipts']:
 if 'raw_b64' not in r:continue
 raw=base64.b64decode(r['raw_b64'],validate=True);assert hashlib.sha256(raw).hexdigest()==r['sha256'];hashes+=1;receipt_times[r['end_utc']]=r['sha256']
 if '/markets/orderbooks?' not in r['url']:continue
 obj=json.loads(raw)
 for b in obj['orderbooks']:
  sides={}
  for side in ('yes','no'):
   levels=[]
   for price,size in b.get('orderbook_fp',{}).get(side+'_dollars',[]):
    p=decimal.Decimal(str(price));q=decimal.Decimal(str(size))
    if p.is_finite() and q.is_finite() and 0<p<1 and q>=1 and p*100==(p*100).to_integral_value():levels.append((int(p*100),float(q)))
   if not levels:break
   best=max(x[0] for x in levels);sides[side]=(best,sum(q for p,q in levels if p==best))
  if len(sides)==2 and sides['yes'][0]+sides['no'][0]<100:books[b['ticker']].append((r['end_utc'],sides))
checks=0
for x in data['result']['intentions']:
 entries=books[x['ticker']];a=next(v for tm,v in entries if tm==x['first_end']);side=x['side'];opp='no' if side=='yes' else 'yes';bid=a[side][0];ask=100-a[opp][0];mid=(bid+ask)/2
 assert (bid,ask,mid)==(x['bid_cents'],x['ask_cents'],x['mid_cents'])
 expected={'mid':math.floor(mid),'mid-1':math.floor(mid)-1,'mid-2':math.floor(mid)-2,'bid+1':bid+1}[x['rule']]
 assert x['paper_bid_cents']==expected and 1<=expected<ask and expected<=mid
 assert math.isclose(x['saving'],(ask-expected)/100,abs_tol=1e-12)
 p=expected/100;assert math.isclose(x['fee_stress_saving'],(ask-expected)/100-.07*p*(1-p),abs_tol=1e-12)
 for q in x['path']:
  b=next(v for tm,v in entries if tm==q['end']);newask=100-b[opp][0]
  assert q['ask_cents']==newask and receipt_times[q['end']]==q['sha256']
 assert (x['plus1_saving'] is not None)==(expected+1<ask and expected+1<=mid)
 if x['plus1_saving'] is not None:
  ps=(expected+1)/100
  assert math.isclose(x['plus1_saving'],ask/100-ps-.07*ps*(1-ps),abs_tol=1e-12)
 assert x['own_size']==a[side][1] and x['ask_size']==a[opp][1]
 assert x['depth_bucket']==('small' if a[side][1]<100 else 'large')
 assert x['through']==any(q['ask_cents']<expected for q in x['path'])

 checks+=1
summary={'raw_response_hashes_verified':hashes,'intention_rows_checked':checks,'unique_tickers':len({x['ticker'] for x in data['result']['intentions']}),'scope':'Book, arithmetic, timing identifiers and response hashes only; not event identity, independent selection completeness, intervening paths, venue clocks, fills or settlement.'}
assert summary==json.loads((P/'verification.json').read_text())
print(json.dumps(summary))
