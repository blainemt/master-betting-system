"""CLA-037 read-only: dump Blaine's Dec 26 32-leg combo (5VBCUX) from the live tracker JSON snapshot.
Reads research/live_tracker/latest.json only (a derived JSON file). Opens no database."""
import json
import sys

root = '/workspace/master-betting'
src = sys.argv[1] if len(sys.argv) > 1 else 'research/live_tracker/latest.json'
d = json.load(open(f'{root}/{src}'))


def walk(o, path=''):
    if isinstance(o, dict):
        if abs(float(o.get('stake') or 0) - 14.8808) < 1e-6 and o.get('n_legs') == 32:
            yield path, o
        for k, v in o.items():
            yield from walk(v, f'{path}/{k}')
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, f'{path}[{i}]')


print('top keys:', list(d.keys()) if isinstance(d, dict) else type(d))
print('generated_at:', d.get('generated_at') if isinstance(d, dict) else None)
seen = 0
for path, o in walk(d):
    seen += 1
    print('=== found at', path)
    for k, v in o.items():
        if not isinstance(v, (list, dict)):
            print(f'  {k}: {v}')
        else:
            print(f'  {k}: <{type(v).__name__} len={len(v)}>')
    legs = []
    for key in ('open_legs', 'won_legs', 'lost_legs', 'legs', 'unknown_legs', 'danger'):
        for leg in o.get(key) or []:
            if isinstance(leg, dict):
                legs.append((key, leg))
    print(f'  -- {len(legs)} leg dicts')
    for key, leg in legs:
        print('   ', key, '|', leg.get('ticker'), '|', leg.get('side'), '|', leg.get('state'), '|', leg.get('live_p'), '|', leg.get('title'),
              '|', {k: v for k, v in leg.items() if k not in ('ticker', 'side', 'state', 'live_p', 'title', 'series', 'game')})
    if seen >= 2:
        break
