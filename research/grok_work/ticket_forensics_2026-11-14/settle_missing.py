"""Fetch any placed-ticket leg markets missing from settlements.json (individual GET, read-only) and merge."""
import json, urllib.request, time
SRC = '/workspace/master-betting/research/live_snipe/nov13_oneoff'
S = json.load(open('settlements.json')); P = json.load(open(f'{SRC}/placed.json'))
for t in ['T50','T100','T250','T500','T1000']:
    for l in P[t]['legs']:
        if S['markets'].get(l['ticker'], {}).get('result') in ('yes','no'): continue
        with urllib.request.urlopen(f"https://api.elections.kalshi.com/trade-api/v2/markets/{l['ticker']}", timeout=30) as r:
            m = json.load(r)['market']
        S['markets'][l['ticker']] = {'result': m.get('result'), 'status': m.get('status'), 'expiration_value': m.get('expiration_value')}
        print(t, l['leg'], m.get('result'), m.get('expiration_value')); time.sleep(0.15)
json.dump(S, open('settlements.json','w'), indent=0)
