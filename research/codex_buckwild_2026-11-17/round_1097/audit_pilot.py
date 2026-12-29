#!/usr/bin/env python3
"""Read only the excluded R803 pilot's prior-day ESPN event statuses."""
import base64
import collections
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent / 'round_803'
PT = ZoneInfo('America/Los_Angeles')
ET = ZoneInfo('America/New_York')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def count_prior(events, cutoff):
    counts = collections.Counter()
    names = collections.Counter()
    for event in events:
        try:
            start = dt.datetime.fromisoformat(event['date'].replace('Z', '+00:00'))
            if start.astimezone(ET).date() != dt.date(2026, 11, 30) or start >= cutoff:
                continue
            status = event['status']['type']
            if status.get('state') != 'post':
                counts['non_post'] += 1
                continue
            counts['post'] += 1
            completed = status.get('completed')
            if completed is True:
                counts['post_completed_true'] += 1
            elif completed is False:
                counts['post_completed_false'] += 1
                names[str(status.get('name', '<missing>'))] += 1
            else:
                counts['post_completion_unknown'] += 1
                names[str(status.get('name', '<missing>'))] += 1
        except (KeyError, TypeError, ValueError) as e:
            raise ValueError('ambiguous prior-day event') from e
    for key in ('non_post', 'post', 'post_completed_true', 'post_completed_false', 'post_completion_unknown'):
        counts.setdefault(key, 0)
    assert counts['post'] == sum(counts[k] for k in ('post_completed_true', 'post_completed_false', 'post_completion_unknown'))
    return dict(counts), dict(names)


def main():
    # Synthetic cases establish that false and absent flags are distinguished.
    def event(state, completed):
        status = {'state': state, 'name': 'TEST'}
        if completed != 'missing':
            status['completed'] = completed
        return {'date': '2026-11-30T20:00:00Z', 'status': {'type': status}}
    now = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)
    test, _ = count_prior([event('post', True), event('post', False), event('post', 'missing'), event('pre', False)], now)
    assert test == {'post': 3, 'post_completed_true': 1, 'post_completed_false': 1, 'post_completion_unknown': 1, 'non_post': 1}

    raw = (ROOT / 'receipt_pilot_2026-12-01.json.gz').read_bytes()
    cohort = json.loads((ROOT / 'cohort_pilot_2026-12-01.json').read_text())
    if sha(raw) != cohort['receipt_sha256'] or cohort['date'] != '2026-12-01' or not cohort['pilot_excluded']:
        raise ValueError('pilot receipt or cohort identity mismatch')
    if cohort['errors'] or cohort['counts']['selected_games'] != len(cohort['selected']):
        raise ValueError('invalid pilot cohort')
    receipt = json.loads(gzip.decompress(raw))
    reads = receipt['reads']
    for read in reads:
        body = base64.b64decode(read['body_b64'], validate=True)
        if read.get('status') != 200 or len(body) != read['bytes'] or sha(body) != read['sha256']:
            raise ValueError('receipt response hash mismatch')
    # Only decode the previous day's schedule as JSON: target-day bodies remain opaque.
    found = [r for r in reads if 'espn.com' in urlparse(r['url']).netloc and parse_qs(urlparse(r['url']).query).get('dates') == ['20261130']]
    if len(found) != 1:
        raise ValueError('prior-day response not unique')
    data = json.loads(base64.b64decode(found[0]['body_b64'], validate=True))
    if not isinstance(data.get('events'), list):
        raise ValueError('previous schedule is absent')
    cutoff = dt.datetime.fromisoformat(reads[-1]['end'])
    counts, names = count_prior(data['events'], cutoff)
    result = {'pilot_only': True, 'receipt_sha256': sha(raw), 'response_hashes_verified': len(reads),
              'cutoff_utc': cutoff.isoformat(), 'cohort_selected_games': len(cohort['selected']),
              'pilot_reported_prior_final_events': cohort['counts']['prior_final_events'],
              'prior_event_counts': counts, 'noncompleted_post_status_names': names}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
