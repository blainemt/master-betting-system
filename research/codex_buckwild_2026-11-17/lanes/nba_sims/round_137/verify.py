#!/usr/bin/env python3
"""Check retained receipt membership and forecast arithmetic without outcomes."""
import base64, datetime as dt, gzip, hashlib, json, math
from pathlib import Path

P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def parse(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
summary=json.loads((P/'retry_summary.json').read_text()); packed=(P/'retry_receipt.json.gz').read_bytes()
assert sha(packed)==summary['receipt_sha256']
receipt=json.loads(gzip.decompress(packed)); assert receipt['result']=={k:v for k,v in summary.items() if k!='receipt_sha256'}
assert receipt['result']['settlement_read'] is False
source=json.dumps(receipt['source_rows'],sort_keys=True,separators=(',',':')).encode();assert sha(source)==summary['source_sha256']
books={};responses=[]
for r in receipt['reads']:
    assert 'error' not in r
    raw=base64.b64decode(r['body'],validate=True); assert sha(raw)==r['sha256'];responses.append(r['url'])
    obj=json.loads(raw)
    for b in obj.get('orderbooks',[]):books[b['ticker']]=(b,r)
assert not any('/markets/' in s and '/orderbooks' not in s for s in responses)
seen=set()
for row in summary['selections']:
    assert row['ticker'] not in seen;seen.add(row['ticker']);b,r=books[row['ticker']]
    assert row['source'] in receipt['source_rows']
    def top(side):
        a=b['orderbook_fp'][side+'_dollars']; p,q=map(float,a[-1]);return 1-p,q
    ya,ys=top('no');na,ns=top('yes')
    assert abs(ya-row['yes_ask'])<1e-10 and abs(na-row['no_ask'])<1e-10 and ys==row['yes_size'] and ns==row['no_size'] and min(ys,ns)>=1
    assert parse(r['end_utc'])+dt.timedelta(minutes=95)<=parse(row['tip'])
    mid=(ya+1-na)/2; x=max(-1,min(1,(row['source']['minutes']-25)/10));lg=math.log(mid/(1-mid))
    for arm,sign in [('plus',1),('minus',-1)]:
        p=1/(1+math.exp(-lg-sign*.2*x));assert abs(row['p_'+arm]-p)<1e-10
        screen=[side for side,prob,ask in [('yes',p,ya),('no',1-p,na)] if prob>ask+.07*ask*(1-ask)]
        assert screen==row['screen_'+arm]
    assert abs(row['mid']-mid)<1e-10 and abs(row['x']-x)<1e-10
failed=json.loads(gzip.decompress((P/'receipt.json.gz').read_bytes()))
assert failed['result']['errors']==["KeyError: 'end'"] and len(failed['reads'])==1 and 'espn.com' in failed['reads'][0]['url']
out={'result':'PASS','receipt_sha256':summary['receipt_sha256'],'response_count':len(responses),'selected':len(seen),'games':len({r['event_id'] for r in summary['selections']}),'checks':'response hashes, stored source membership, selected book levels, 95-minute timing, formulas and screens; failed attempt had schedule only','limits':'does not independently reconstruct complete candidate eligibility, identity, settlement rules, quote persistence or actual fills'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
