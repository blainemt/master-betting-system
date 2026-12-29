"""Exp 174: public read-only Kalshi GET /markets for leg results of Dec 1-3 receipts (same call as Blindspots)."""
import json, time, urllib.request, urllib.parse
R='/workspace/master-betting'
rows=[json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
T=sorted({l['ticker'] for r in rows if r.get('legs') and str(r.get('ts_pt') or r.get('placed_at') or '')[:10] in ('2026-12-01','2026-12-02','2026-12-03') for l in r['legs']})
out={}
for i in range(0,len(T),40):
    b=T[i:i+40]; u='https://api.elections.kalshi.com/trade-api/v2/markets?limit=100&tickers='+','.join(b)
    for att in range(3):
        try:
            d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'strategy-lab-readonly'}),timeout=30)); break
        except Exception as e: time.sleep(2); d={'markets':[],'err':str(e)}
    for m in d['markets']: out[m['ticker']]=dict(status=m.get('status'),result=m.get('result'),floor_strike=m.get('floor_strike'),expiration_value=m.get('expiration_value'))
    time.sleep(0.3)
import datetime
json.dump(dict(fetched_pt=datetime.datetime.now().astimezone().isoformat(),n_requested=len(T),n_returned=len(out),markets=out),open(f'{R}/research/strategy_lab/exp174_leg_results.json','w'),indent=0)
print(len(T),len(out))
import collections; print(collections.Counter((v['status'],v['result']) for v in out.values()))
