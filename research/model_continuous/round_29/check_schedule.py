#!/usr/bin/env python3
"""Read ESPN schedule start fields only; never read or report scores or results."""
import datetime as dt
import json
import urllib.parse
import urllib.request
from pathlib import Path

T0 = dt.datetime.fromisoformat('2026-11-29T08:25:44+00:00')
NOW = dt.datetime.now(dt.timezone.utc)
rows = []
for sport, league in [('basketball', 'nba'), ('basketball', 'mens-college-basketball'), ('football', 'nfl'), ('football', 'college-football'), ('hockey', 'nhl')]:
    for date in ('20261128', '20261129'):
        params = {'dates': date, 'limit': '1000'}
        if 'college' in league:
            params['groups'] = '50' if sport == 'basketball' else '80'
        url = f'https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/scoreboard?' + urllib.parse.urlencode(params)
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=12) as f:
                payload = json.load(f)
            events = payload.get('events', [])
            starts = [(dt.datetime.fromisoformat(e['date'].replace('Z', '+00:00')), e.get('name', '')) for e in events if e.get('date')]
            started = [{'start': t.isoformat(), 'name': n} for t, n in starts if T0 < t <= NOW]
            future = [(t, n) for t, n in starts if t > T0]
            earliest = min(future, default=None)
            rows.append({'league': league, 'date_parameter': date, 'url': url, 'events_returned': len(events), 'missing_start': len(events)-len(starts), 'post_T0_started_by_check': started, 'earliest_post_T0': {'start': earliest[0].isoformat(), 'name': earliest[1]} if earliest else None})
        except Exception as exc:
            rows.append({'league': league, 'date_parameter': date, 'url': url, 'error': f'{type(exc).__name__}: {exc}'})
result = {'checked_at_utc': NOW.isoformat(), 'T0_utc': T0.isoformat(), 'method': 'scheduled event date and name only; no status or scores inspected', 'rows': rows}
Path('research/model_continuous/round_29/schedule_check.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
