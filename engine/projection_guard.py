"""Projection provenance checks; no network or database writes."""
import csv
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from functools import lru_cache
from zoneinfo import ZoneInfo

LIVE_FROM = '2026-10-31'
# app.tick refreshes data/predictions every 20h; allow 4h for its sequential
# subprocess queue (8 jobs, each timeout 20min). Fixed from cadence, not results.
MAX_AGE_HOURS = 24
ROOT = Path(__file__).resolve().parents[1]
PT = ZoneInfo('America/Los_Angeles')
LOG = logging.getLogger(__name__)


def enabled(slate_date, flag='PROJECTION_PROVENANCE_GUARD'):
    return str(slate_date)[:10] >= LIVE_FROM and os.environ.get(flag, '1') != '0'


def stamp(value):
    dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    if dt.tzinfo is None:
        raise ValueError('timestamp needs timezone')
    return dt


def team(value, league):
    value = str(value or '').upper().strip()
    aliases = {'nhl': {'NJ': 'NJD', 'LA': 'LAK', 'SJ': 'SJS', 'TB': 'TBL', 'UTAH': 'UTA'},
               'nba': {'UTAH': 'UTA', 'NY': 'NYK', 'GS': 'GSW', 'SA': 'SAS', 'NO': 'NOP'},
               'nfl': {'WSH': 'WAS', 'JAC': 'JAX', 'LA': 'LAR'}}
    return aliases.get(league, {}).get(value, value)


@lru_cache(maxsize=4)
def _nfl_event_ids(path, modified):
    with open(path) as stream:
        return {r['game_id']: {k: r.get(k) for k in ('espn', 'home_team', 'away_team', 'gameday')}
                for r in csv.DictReader(stream)}


def event_matches(player, row, slate_date):
    """Native IDs must match; NHL/nflverse IDs use cached schedule bridges."""
    source, target = str(player.get('event_id') or ''), str(row.get('event_id') or '')
    if not source or not target:
        return False
    if source == target:
        return True
    if row.get('league') == 'nfl':
        path = ROOT / 'data/raw/nfl_games.csv'
        try:
            event = _nfl_event_ids(str(path), path.stat().st_mtime_ns).get(source, {})
            return (event.get('espn') == target
                    and team(event.get('home_team'), 'nfl') == team(row.get('home_abbr'), 'nfl')
                    and team(event.get('away_team'), 'nfl') == team(row.get('away_abbr'), 'nfl')
                    and event.get('gameday') == stamp(row.get('start_utc')).astimezone(PT).date().isoformat())
        except (OSError, ValueError, KeyError, TypeError):
            return False
    if row.get('league') != 'nhl':
        return False
    # A projection's previous date can never establish today's different game.
    path = ROOT / 'data/raw/nhl_v2/schedule' / (str(slate_date)[:10] + '.json')
    try:
        data = json.loads(path.read_text())
        for week in data.get('gameWeek', []):
            for game in week.get('games', []):
                if str(game.get('id')) != source:
                    continue
                return (team(game['homeTeam']['abbrev'], 'nhl') == team(row.get('home_abbr'), 'nhl')
                        and team(game['awayTeam']['abbrev'], 'nhl') == team(row.get('away_abbr'), 'nhl')
                        and stamp(game['startTimeUTC']) == stamp(row.get('start_utc')))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return False


def reason(meta, player, row, slate_date, as_of):
    try:
        age = (stamp(as_of) - stamp(meta.get('generated'))).total_seconds() / 3600
    except (ValueError, TypeError):
        return 'projection timestamp missing or invalid'
    if not 0 <= age <= MAX_AGE_HOURS:
        return 'projection outside 24h freshness window'
    lg = row.get('league')
    sides = {team(row.get(k), lg) for k in ('home_abbr', 'away_abbr')} - {''}
    if len(sides) != 2 or team(player.get('team'), lg) not in sides:
        return 'projection team does not match target event teams'
    if not event_matches(player, row, slate_date):
        return 'projection event does not match target event'
    return None


def log_abstention(row, why):
    LOG.warning('projection abstain league=%s event=%s player=%s reason=%s',
                row.get('league'), row.get('event_id'), row.get('player'), why)
