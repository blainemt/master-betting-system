#!/usr/bin/env python3
"""Calendar upper bounds from R811/R814/R815/R816 protocols; no cohort data."""
from datetime import date, timedelta
import json


def days(start, end):
    return (end - start).days + 1


def window(month_day_start, month_day_end):
    return tuple(date.fromisoformat('2026-' + x) for x in (month_day_start, month_day_end))

source = window('12-02', '12-24')
discovery = window('12-02', '12-12')
validation = window('12-13', '12-24')
short_rest = window('12-03', '12-12')
assert [days(*w) for w in (source, discovery, validation, short_rest)] == [23, 11, 12, 10]
rows = {}
for study in ('R811', 'R814', 'R815', 'R816'):
    discovery_days = days(*(short_rest if study == 'R816' else discovery))
    validation_days = days(*validation)
    rows[study] = {'discovery_calendar_max': discovery_days,
                   'validation_calendar_max': validation_days,
                   'required_dates_per_split': 10,
                   'discovery_max_unrepresented_dates': discovery_days - 10,
                   'validation_max_unrepresented_dates': validation_days - 10}
# The R816 pregame feature requires both the target and previous-day source capture.
required_discovery_sources = [date(2026, 12, 2) + timedelta(days=i) for i in range(11)]
assert required_discovery_sources[-1] == date(2026, 12, 12)
result = {'source_calendar_days': days(*source), 'studies': rows,
          'R816_discovery_required_source_dates': [x.isoformat() for x in required_discovery_sources],
          'meaning': 'upper bounds only; no assertion of actual capture, selection, settlement or eligibility'}
print(json.dumps(result, indent=2))
