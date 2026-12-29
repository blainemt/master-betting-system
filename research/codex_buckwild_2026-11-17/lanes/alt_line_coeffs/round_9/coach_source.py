#!/usr/bin/env python3
"""Read timestamped local ESPN roster snapshots; no network, bets or database writes.

Filesystem mtime is used conservatively with the payload timestamp. This is an
observation timestamp, not proof that a coach served earlier or since when.
"""
import datetime as dt
import hashlib
import json
from pathlib import Path

UTC = dt.timezone.utc
ROOT = Path(__file__).resolve().parents[5]
ROSTERS = ROOT / 'data/raw/nba_v2/rosters'


def stamp(value):
    result = dt.datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('timestamp must include timezone')
    return result.astimezone(UTC)


def read_snapshot(path, decision):
    decision = stamp(decision) if isinstance(decision, str) else decision
    if decision.tzinfo is None:
        raise ValueError('decision requires timezone')
    raw = Path(path).read_bytes()
    data = json.loads(raw)
    captured = stamp(data['timestamp'])
    modified = dt.datetime.fromtimestamp(Path(path).stat().st_mtime, UTC)
    known = max(captured, modified)
    if known > decision:
        return None
    team = data.get('team') or {}
    coaches = data.get('coach') or []
    if not team.get('id') or not team.get('abbreviation') or len(coaches) != 1:
        return None
    coach = coaches[0]
    if not coach.get('id') or not coach.get('firstName') or not coach.get('lastName'):
        return None
    return {'team_id': str(team['id']), 'team': team['abbreviation'],
            'coach_id': str(coach['id']),
            'coach_name': coach['firstName'] + ' ' + coach['lastName'],
            'known_at': known.isoformat(), 'payload_at': captured.isoformat(),
            'file_mtime_at': modified.isoformat(), 'source_path': str(path),
            'source_sha256': hashlib.sha256(raw).hexdigest(),
            'team_tenure': None, 'team_tenure_reason': 'no team-specific start date'}


def latest_observations(directory, decision):
    latest = {}
    for path in sorted(Path(directory).glob('*/*.json')):
        try:
            row = read_snapshot(path, decision)
        except (ValueError, KeyError, TypeError, OSError, json.JSONDecodeError):
            continue
        if row and (row['team_id'] not in latest or row['known_at'] > latest[row['team_id']]['known_at']):
            latest[row['team_id']] = row
    return latest


def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--as-of', required=True, help='ISO timestamp with timezone')
    args = p.parse_args()
    rows = latest_observations(ROSTERS, stamp(args.as_of))
    print(json.dumps({'as_of': stamp(args.as_of).isoformat(), 'teams_observed': len(rows),
                      'observations': sorted(rows.values(), key=lambda x: x['team'])}, indent=2))

if __name__ == '__main__':
    main()
