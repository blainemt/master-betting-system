#!/usr/bin/env python3
import base64,datetime as dt,hashlib,json,urllib.request
from pathlib import Path
p=Path(__file__).resolve().parent
url='https://api.elections.kalshi.com/trade-api/v2/series/KXNBATOTAL'
start=dt.datetime.now(dt.timezone.utc).isoformat()
with urllib.request.urlopen(url,timeout=15) as r:raw=r.read();status=r.status
end=dt.datetime.now(dt.timezone.utc).isoformat();b=json.loads(raw);term=b['series']['contract_terms_url']
if term!='https://assets.kalshi.com/contract_terms/BASKETBALLTOTALS.pdf':raise ValueError('series terms differ')
a={'url':url,'start_utc':start,'end_utc':end,'status':status,'body_b64':base64.b64encode(raw).decode(),'sha256':hashlib.sha256(raw).hexdigest(),'pdf_url':term,'pdf_sha256':hashlib.sha256((p/'BASKETBALLTOTALS.pdf').read_bytes()).hexdigest(),'note':'Series metadata retrieved after book capture; PDF retrieved before this metadata receipt. No venue authentication or immutable historical rule version established.'}
with (p/'terms_receipt.json').open('x') as f:json.dump(a,f,indent=2);f.write('\n')
