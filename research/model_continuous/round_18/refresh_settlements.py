#!/usr/bin/env python3
"""Single-worker, read-only public market GET for every preregistered pending record."""
import datetime,json,math,time,urllib.request,urllib.error
from pathlib import Path
root=Path(__file__).resolve().parents[3]
out=Path(__file__).parent/'settlement_refresh.json'
def num(v):
    try:
        x=float(v)
        if 1<x<=100:x/=100
        return x if 0<x<1 and math.isfinite(x) else None
    except (TypeError,ValueError):return None
rows=json.loads((root/'research/strategy_lab/real_legs_graded.json').read_text())
tickers=sorted({r['ticker'] for r in rows if '2026-11-20' <= str(r.get('date') or '') <= '2026-11-29' and str(r.get('ticker') or '').startswith('KXNHLPTS-') and str(r.get('side') or '').lower()=='no' and (r.get('hit') is None or r.get('hit') not in (0,1)) and num(r.get('p')) is not None and num(r.get('ask')) is not None})
records={}
for ticker in tickers:
    url='https://api.elections.kalshi.com/trade-api/v2/markets/'+ticker
    stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'model-continuous-settlement-audit'}),timeout=15) as response:
            records[ticker]={'captured_at_utc':stamp,'http_status':response.status,'body':json.loads(response.read())}
    except (urllib.error.URLError,TimeoutError,ValueError) as e:records[ticker]={'captured_at_utc':stamp,'error':str(e)}
    time.sleep(.3)
out.write_text(json.dumps({'scope':'all in-scope pending records with p and ask','records':records},indent=2,sort_keys=True)+'\n')
from collections import Counter
print('requested',len(tickers),'result',dict(Counter(v.get('body',{}).get('market',{}).get('result','error') for v in records.values())))
