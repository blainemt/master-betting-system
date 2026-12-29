"""Settle Nov 13 one-off Kalshi ticket legs + scored pool via public Kalshi market API (read-only)."""
import json, time, urllib.request, collections, os
SRC = '/workspace/master-betting/research/live_snipe/nov13_oneoff'
API = 'https://api.elections.kalshi.com/trade-api/v2'
def get(url):
    for i in range(5):
        try:
            with urllib.request.urlopen(url, timeout=30) as r: return json.load(r)
        except Exception as e:
            time.sleep(1.5*(i+1)); err = e
    raise err
placed = json.load(open(f'{SRC}/placed.json'))
scored = json.load(open(f'{SRC}/scored.json'))
scored = scored if isinstance(scored, list) else [x for v in scored.values() for x in (v if isinstance(v, list) else [])]
events = set()
for t in ['T50','T100','T250','T500','T1000']:
    for l in placed[t]['legs']: events.add(l['ticker'].rsplit('-',1)[0])
for x in scored:
    if isinstance(x, dict) and 'event' in x: events.add(x['event'])
print('events', len(events))
res = {}
for ev in sorted(events):
    cursor = ''
    while True:
        j = get(f'{API}/markets?event_ticker={ev}&limit=1000' + (f'&cursor={cursor}' if cursor else ''))
        for m in j.get('markets', []):
            res[m['ticker']] = {'result': m.get('result'), 'status': m.get('status'), 'expiration_value': m.get('expiration_value')}
        cursor = j.get('cursor')
        if not cursor or not j.get('markets'): break
    time.sleep(0.12)
combos = {}
for t in ['T50','T100','T250','T500','T1000']:
    m = get(f"{API}/markets/{placed[t]['market']}")['market']
    combos[t] = {k: m.get(k) for k in ('result','status','expiration_value','settlement_value_dollars')}
json.dump({'markets': res, 'combos': combos}, open('settlements.json','w'), indent=0)
print('markets', len(res), collections.Counter(v['result'] for v in res.values()), combos)
