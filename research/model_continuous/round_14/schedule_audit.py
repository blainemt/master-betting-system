#!/usr/bin/env python3
"""Schedule-only feasibility audit; never reads scores or odds."""
import calendar
import csv
import datetime as dt
import hashlib
import json
import pathlib
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'data/raw/nfl_games.csv'
OUT = pathlib.Path(__file__).with_name('schedule_audit.json')
FIELDS = ('game_id', 'season', 'game_type', 'gameday', 'weekday',
          'gametime', 'away_team', 'home_team', 'espn')
ET = ZoneInfo('America/New_York')
ALIASES = {'WSH': 'WAS', 'LAR': 'LA'}


def holiday(year):
    return dt.date(year, 11, 1 + (3 - dt.date(year, 11, 1).weekday()) % 7 + 21)


def source_rows():
    with SOURCE.open(newline='') as f:
        rows = csv.DictReader(f)
        return [{k: row[k] for k in FIELDS} for row in rows
                if row['season'] in {str(y) for y in range(2021, 2027)}
                and row['game_type'] == 'REG']


def espn_day(day):
    params = urllib.parse.urlencode({'dates': day.strftime('%Y%m%d'), 'limit': 100})
    url = 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?' + params
    req = urllib.request.Request(url, headers={'User-Agent': 'schedule-feasibility-audit/1.0'})
    with urllib.request.urlopen(req, timeout=20) as response:
        payload = json.load(response)
    result = []
    for event in payload.get('events', []):
        instant = dt.datetime.fromisoformat(event['date'].replace('Z', '+00:00'))
        if instant.astimezone(ET).date() != day:
            continue
        competition, = event['competitions']
        sides = {c['homeAway']: ALIASES.get(c['team']['abbreviation'], c['team']['abbreviation'])
                 for c in competition['competitors']}
        assert set(sides) == {'home', 'away'} and sides['home'] != sides['away']
        result.append({'espn': str(event['id']), 'away_team': sides['away'],
                       'home_team': sides['home'],
                       'status': event['status']['type']['name']})
    return {'url': url, 'events': sorted(result, key=lambda r: r['espn'])}


def main():
    rows = source_rows()
    results = []
    for year in range(2021, 2027):
        thursday = holiday(year)
        sunday = thursday + dt.timedelta(days=3)
        days = []
        for day in (thursday, sunday):
            selected = [r for r in rows if r['season'] == str(year) and r['gameday'] == day.isoformat()]
            assert len({r['game_id'] for r in selected}) == len(selected)
            assert all(r['home_team'] and r['away_team'] and r['home_team'] != r['away_team'] for r in selected)
            teams = [r[k] for r in selected for k in ('home_team', 'away_team')]
            assert len(teams) == len(set(teams))
            assert all(r['weekday'] == calendar.day_name[day.weekday()] for r in selected)
            crosscheck = espn_day(day)
            left = {(r['espn'], r['away_team'], r['home_team']) for r in selected}
            right = {(r['espn'], r['away_team'], r['home_team']) for r in crosscheck['events']}
            days.append({'date_et': day.isoformat(), 'nflverse': selected,
                         'espn': crosscheck, 'teams': sorted(teams),
                         'exact_event_identity_agreement': left == right and bool(left)})
        results.append({'year': year, 'thursday': days[0], 'sunday': days[1],
                        'overlap': sorted(set(days[0]['teams']) & set(days[1]['teams']))})
    out = {'created_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
           'nflverse_file': str(SOURCE.relative_to(ROOT)),
           'nflverse_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
           'definition': 'ET fourth Thursday of November and the immediately following Sunday',
           'espn_caveat': 'Current ESPN scoreboard schedule, not an independent original-publication timestamp.',
           'years': results}
    OUT.write_text(json.dumps(out, indent=2) + '\n')
    for y in results:
        print(y['year'], y['thursday']['date_et'], len(y['thursday']['teams']),
              y['sunday']['date_et'], len(y['sunday']['teams']),
              'overlap', y['overlap'], 'event_match',
              y['thursday']['exact_event_identity_agreement'], y['sunday']['exact_event_identity_agreement'])


if __name__ == '__main__':
    main()
