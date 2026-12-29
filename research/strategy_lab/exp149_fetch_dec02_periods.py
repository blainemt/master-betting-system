#!/usr/bin/env python3
"""Exp 149 helper: public unauthenticated Kalshi GET /markets/{ticker} for the Dec 2 PT half/quarter/period markets listed in
research/kalshi_scout/half_period_legs.json (Market Scout snapshot of OPEN markets fetched 2026-12-02 18:32 PT, pre-tip asks).  Read-only, no orders, no RFQs.
Output: exp149_data/dec02_period_results.json {ticker: {result, status, settlement_value_dollars}} (fetched time stamped)."""
import os, json, time, datetime as dt, urllib.request, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); B = 'https://api.elections.kalshi.com/trade-api/v2'
L = json.load(open(os.path.join(H, '..', 'kalshi_scout', 'half_period_legs.json')))['legs']
T = sorted({l['ticker'] for l in L if l.get('tonight_dec02_pt')})
out = {}
def get(u):
    for i in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(3 * (i + 1)); continue
            if e.code == 404: return None
            time.sleep(2)
        except Exception: time.sleep(2)
    return None
for t in T:
    j = get(f'{B}/markets/{t}'); m = (j or {}).get('market') or {}
    out[t] = dict(result=m.get('result'), status=m.get('status'), settlement_value_dollars=m.get('settlement_value_dollars'), close_time=m.get('close_time'))
    time.sleep(0.12)
json.dump(dict(fetched_pt=dt.datetime.now().astimezone().isoformat(), source='public GET /trade-api/v2/markets/{ticker}', n=len(out), markets=out), open(os.path.join(H, 'exp149_data', 'dec02_period_results.json'), 'w'), indent=0)
print('done', len(out))
