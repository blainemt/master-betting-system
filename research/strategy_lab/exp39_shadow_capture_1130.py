#!/usr/bin/env python3
"""Exp 39 step C: SHADOW forward capture for PREREG_EXP21 (NBA 3PT rung>=5) on the 2026-11-30 slate, because the paper-trial
daily build did not run on 11-30 (no days/2026-11-30). Read-only Kalshi public GET /markets (series KXNBA3PT, status open).
Deviation from prereg: capture is ~16:2x PT (not the ~11 AM build), only still-open markets; recorded as SHADOW, not counted
toward the prereg verdict unless the owner accepts the substitute source. Also pulls ESPN scoreboard for tip times. PAPER ONLY."""
import json, time, requests, datetime, os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exp39_cache')
now = datetime.datetime.now(datetime.timezone.utc).isoformat()
mk, cur = [], None
while True:
    p = dict(series_ticker='KXNBA3PT', status='open', limit=1000)
    if cur: p['cursor'] = cur
    for k in range(8):
        r = requests.get('https://api.elections.kalshi.com/trade-api/v2/markets', params=p, timeout=60)
        if r.status_code != 429: break
        time.sleep(3 * (k + 1))
    r.raise_for_status(); j = r.json(); mk += j.get('markets', []); cur = j.get('cursor')
    if not cur: break
    time.sleep(1.5)
def px(m, k):
    v = m.get(k + '_dollars')
    if v is not None: return float(v)
    v = m.get(k); return None if v is None else float(v) / 100
rows = [dict(ticker=m['ticker'], rung=int(m['ticker'].split('-')[-1]) if m['ticker'].split('-')[-1].isdigit() else None, yes_ask=px(m, 'yes_ask'), no_ask=px(m, 'no_ask'),
             yes_bid=px(m, 'yes_bid'), status=m.get('status')) for m in mk if '26NOV30' in m['ticker']]
try:
    sb = requests.get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard', params=dict(dates='20261130'), timeout=30).json()
    tips = [dict(name=e['shortName'], date_utc=e['date'], state=e['status']['type']['state']) for e in sb.get('events', [])]
except Exception as ex: tips = str(ex)
json.dump(dict(captured_utc=now, n_open_series=len(mk), n_nov30=len(rows), n_rung_ge5=sum(1 for r in rows if (r['rung'] or 0) >= 5), tips=tips, rows=rows),
          open(os.path.join(OUT, 'shadow_nba3pt_2026-11-30.json'), 'w'), indent=1)
print(now, len(mk), len(rows), sum(1 for r in rows if (r['rung'] or 0) >= 5)); print(json.dumps(tips, indent=0))
