#!/usr/bin/env python3
"""Fetch ESPN NFL injuries + scoreboard state for a date. Usage: injuries.py YYYYMMDD TEAM1 TEAM2"""
import json, sys, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
PT = ZoneInfo('America/Los_Angeles')
def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
date, teams = sys.argv[1], set(sys.argv[2:])
now = datetime.now(PT).isoformat()
inj = get('https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries')
sb = get(f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={date}')
json.dump(dict(captured_at_pt=now, data=inj), open('espn_injuries_nfl.json', 'w'))
json.dump(dict(captured_at_pt=now, data=sb), open(f'espn_scoreboard_{date}.json', 'w'))
for e in sb['events']:
    print('GAME', e['name'], e['date'], e['status']['type']['state'], e['status']['type']['detail'])
for t in inj.get('injuries', []):
    if not any(x.lower() in t.get('displayName', '').lower() for x in teams):
        continue
    for i in t.get('injuries', []):
        print(t['displayName'][:12], '|', i['athlete']['displayName'], '|', i['athlete'].get('position', {}).get('abbreviation'), '|', i.get('status'), '|', (i.get('shortComment') or '')[:110])
