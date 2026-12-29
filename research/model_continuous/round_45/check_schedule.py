#!/usr/bin/env python3
"""Record event times and final statuses only; never save scores or outcomes."""
import datetime as dt
import json
import urllib.request
from pathlib import Path

UTC = dt.timezone.utc
T0 = dt.datetime.fromisoformat('2026-11-29T08:25:44+00:00')
leagues = [('basketball','nba',''), ('basketball','mens-college-basketball','&groups=50'), ('football','nfl',''), ('football','college-football','&groups=80'), ('hockey','nhl','')]
rows = []
for sport, league, extra in leagues:
    for day in ('20261128', '20261129'):
        url = f'https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/scoreboard?dates={day}&limit=1000{extra}'
        row = {'league': league, 'date_parameter': day, 'url': url}
        try:
            with urllib.request.urlopen(url, timeout=20) as response:
                data = json.load(response)
            now = dt.datetime.now(UTC)
            row.update(checked_at_utc=now.isoformat(), events_returned=len(data['events']), missing_start=0, started=[])
            for event in data['events']:
                try:
                    start = dt.datetime.fromisoformat(event['date'].replace('Z', '+00:00'))
                except (KeyError, ValueError):
                    row['missing_start'] += 1
                    continue
                if T0 < start <= now:
                    status = event.get('status', {}).get('type', {})
                    row['started'].append({'id':event.get('id'), 'name':event.get('name'), 'scheduled_start':start.isoformat(), 'status_name':status.get('name'), 'completed':status.get('completed')})
        except Exception as exc:
            row['error'] = f'{type(exc).__name__}: {exc}'
        rows.append(row)
out = {'T0_utc':T0.isoformat(), 'method':'event scheduled date, name, and status only; no score or settlement inspected', 'rows':rows}
Path('research/model_continuous/round_45/schedule_check.json').write_text(json.dumps(out, indent=2)+'\n')
print(json.dumps(out, indent=2))
