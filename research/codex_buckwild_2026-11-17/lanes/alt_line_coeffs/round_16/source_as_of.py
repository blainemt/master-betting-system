"""Fail-closed access to timestamped public observations for future decisions.

The collector's manifest authenticates bytes as collected, not correctness or
completeness of the upstream feed. This does not establish a last-30 window,
coach tenure, a team rating, or an eligible model coefficient by itself.
"""
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path


def timestamp(value):
    result = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError('timezone-aware timestamp required')
    return result.astimezone(dt.timezone.utc)


def read_as_of(path, expected_sha256, decision_at, target_event_id=None):
    blob = Path(path).read_bytes()
    if hashlib.sha256(blob).hexdigest() != expected_sha256:
        raise ValueError('archive hash mismatch')
    record = json.loads(gzip.decompress(blob))
    decision = timestamp(decision_at)
    observed = timestamp(record['known_at'])
    if observed > decision:
        raise ValueError('source observed after decision')
    if not record['url'].startswith('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='):
        raise ValueError('unexpected source')
    event_id = record['url'].split('=')[-1]
    header = record['payload']['header']
    if not event_id.isdigit() or str(header['id']) != event_id:
        raise ValueError('event identity mismatch')
    if target_event_id is not None and event_id == str(target_event_id):
        raise ValueError('target game excluded')
    competitions = header['competitions']
    if len(competitions) != 1:
        raise ValueError('ambiguous competition')
    event = competitions[0]
    if event['status']['type'].get('completed') is not True:
        raise ValueError('game is not final')
    if timestamp(event['date']) >= decision:
        raise ValueError('game does not precede decision')
    if 'boxscore' not in record['payload']:
        raise ValueError('missing boxscore')
    return record
