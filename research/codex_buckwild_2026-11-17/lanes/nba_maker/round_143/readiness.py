#!/usr/bin/env python3
"""Outcome-blind calendar certificate. No data access or settlement scoring."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
import json


def inclusive_dates(first, last):
    start, end = date.fromisoformat(first), date.fromisoformat(last)
    if end < start:
        raise ValueError('end precedes start')
    return (end - start).days + 1


def certificate():
    windows = {
        'R139': {'discovery': ('2026-12-01', '2026-12-01'), 'validation': ('2026-12-02', '2026-12-07')},
        'R140': {'discovery': ('2026-12-01', '2026-12-07'), 'validation': ('2026-12-15', '2026-12-21')},
    }
    result = {}
    for study, splits in windows.items():
        result[study] = {name: {'start': a, 'end': b, 'maximum_dates': inclusive_dates(a, b),
                                 'can_reach_20_dates': inclusive_dates(a, b) >= 20}
                         for name, (a, b) in splits.items()}
    embargo = datetime(2026, 12, 11, 12, tzinfo=ZoneInfo('America/Los_Angeles'))
    return {'calendar_upper_bounds': result, 'embargo_pt': embargo.isoformat(),
            'embargo_utc': embargo.astimezone(timezone.utc).isoformat(),
            'economic_tests_scored': 0, 'economic_preregistrations_opened': 0,
            'note': 'Calendar limits only; actual coverage, later seals, finality, queue and grader remain unverified.'}


if __name__ == '__main__':
    print(json.dumps(certificate(), indent=2, sort_keys=True))
