"""One fixed public GET discovery and one receipt; no orders or RFQs."""
import hashlib,json,re
from pathlib import Path
import quote_receipt as q

HERE=Path(__file__).resolve().parent
query='?series_ticker=KXNHLGAME&status=open&limit=100'
d=q.fetch(query)
result={'discovery':d,'selected_ticker':None,'selection':'lexicographically first active KXNHLGAME ticker in first response page','errors':[]}
if not d.get('error'):
 try:
  rows=json.loads(d['body_utf8'])['markets']
  tickers=sorted(x['ticker'] for x in rows if isinstance(x,dict) and x.get('status')=='active' and isinstance(x.get('ticker'),str) and x['ticker'].startswith('KXNHLGAME-') and q.TICKER.fullmatch(x['ticker']))
  result['matching_active_tickers']=len(tickers)
  result['selected_ticker']=tickers[0] if tickers else None
  if not tickers: result['errors'].append('no_matching_active_market')
 except (ValueError,KeyError,TypeError): result['errors'].append('malformed_discovery')
else: result['errors'].append('discovery_failed')
with (HERE/'discovery.json').open('x') as f: json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
if result['selected_ticker']:
 rec=q.capture(result['selected_ticker'],'live_receipt.json')
 print(json.dumps({'selected_ticker':result['selected_ticker'],'matching_active_tickers':result['matching_active_tickers'],'interpretation':rec['interpretation']}))
else: print(json.dumps({'errors':result['errors'],'http_status':d.get('http_status'),'error':d.get('error')}))
