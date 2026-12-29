#!/usr/bin/env python3
"""Retrieve only public rule documents; never request market or game results."""
from datetime import datetime,timezone
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
import hashlib,json
from pathlib import Path

sources={
 'cftc_amendment':'https://www.cftc.gov/filings/orgrules/rules11232657426.pdf',
 'cftc_nov20_listing':'https://www.cftc.gov/filings/ptc/ptc11202656408.pdf',
 'pra_history':'https://ruleswatch.com/series/KXNBAPRA',
 'reb_history':'https://ruleswatch.com/series/KXNBAREB',
 'ast_history':'https://ruleswatch.com/series/KXNBAAST',
 'wayback_index':'https://web.archive.org/cdx/search/cdx?url=assets.kalshi.com%2Fcontract_terms%2FNBAPLAYERSTAT.pdf&output=json&filter=statuscode%3A200&collapse=digest',
}
results={}
for name,url in sources.items():
 start=datetime.now(timezone.utc).isoformat()
 try:
  with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0 research-custody-review'}),timeout=15) as resp:
   data=resp.read(2_000_001)
   if len(data)>2_000_000: raise ValueError('response exceeds 2MB safety cap')
   results[name]={'url':url,'start_utc':start,'end_utc':datetime.now(timezone.utc).isoformat(),'status':resp.status,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'content_type':resp.headers.get('Content-Type')}
   if name.startswith('cftc_') and data.startswith(b'%PDF'):
    (Path(__file__).parent / (name+'.pdf')).write_bytes(data)
 except (HTTPError,URLError,TimeoutError,ValueError,OSError) as exc:
  results[name]={'url':url,'start_utc':start,'end_utc':datetime.now(timezone.utc).isoformat(),'error':str(exc)}
(Path(__file__).parent/'custody.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
print(json.dumps(results,indent=2,sort_keys=True))
