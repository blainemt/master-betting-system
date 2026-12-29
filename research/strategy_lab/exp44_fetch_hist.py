"""Exp 44: page Kalshi public GET /historical/markets?series_ticker=KXNFLGAME (read-only, no auth). Outcomes cached, not analysed here."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exp37_fetch as F
C = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exp44_cache')
out, cur = [], ''
while True:
    d = F.get(f'{F.B}/historical/markets?series_ticker=KXNFLGAME&limit=1000' + (f'&cursor={cur}' if cur else ''))
    out += d.get('markets', []); cur = d.get('cursor')
    if not cur or not d.get('markets'): break
    time.sleep(0.3)
json.dump(out, open(os.path.join(C, 'hist_mk_KXNFLGAME.json'), 'w'))
import collections
print(len(out), sorted(collections.Counter(m['event_ticker'].split('-')[1][:5] for m in out).items()))
