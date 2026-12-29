#!/usr/bin/env python3
"""Exp 180: fetch public Kalshi leg-market results (read-only GET, no key) for every leg on Dec 1-3 receipt tickets. Writes exp180_leg_results.json {ticker: {status,result}}."""
import json, time, urllib.request, urllib.parse
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'
rows = [json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]; T = {}
for r in rows:
    if r.get('legs') and str(r.get('ts_pt'))[:10] >= '2026-12-01' and all(isinstance(l, dict) for l in r['legs']): T[r.get('ticker')] = r
tick = sorted({l['ticker'] for r in T.values() for l in r['legs']}); out = {}
for i in range(0, len(tick), 50):
    ch = tick[i:i + 50]
    for k in range(3):
        try:
            j = json.load(urllib.request.urlopen(urllib.request.Request('https://api.elections.kalshi.com/trade-api/v2/markets?limit=100&tickers=' + urllib.parse.quote(','.join(ch)), headers={'User-Agent': 'strategy-lab-readonly'}), timeout=30)); break
        except Exception as e: j = None; time.sleep(1 + k)
    for m in (j or {}).get('markets', []): out[m['ticker']] = dict(status=m.get('status'), result=m.get('result'), close_time=m.get('close_time'))
import datetime
json.dump(dict(fetched_pt=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), n_requested=len(tick), n_returned=len(out), legs=out), open(f'{SD}/exp180_leg_results.json', 'w'))
import collections; print(len(tick), len(out), collections.Counter((v['status'], v['result']) for v in out.values()))
