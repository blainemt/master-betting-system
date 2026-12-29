#!/usr/bin/env python3
"""Post-embargo, read-only R803 fatigue provenance audit; never scores outcomes."""
import argparse
import base64
from collections import Counter
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

PT = ZoneInfo('America/Los_Angeles')
ET = ZoneInfo('America/New_York')
NOT_BEFORE = dt.datetime(2026, 12, 18, 12, tzinfo=PT)


def gate(now, confirmation):
    if now.tzinfo is None or now < NOT_BEFORE:
        raise PermissionError('R803 embargo: do not open cohort or receipt before Dec 18 noon PT')
    if not confirmation:
        raise PermissionError('manually verify all original, finality and overlapping-seal gates first')


def timestamp(value):
    value = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if value.tzinfo is None:
        raise ValueError('naive timestamp')
    return value


def identity(value):
    if value is None or isinstance(value, (bool, dict, list)) or not str(value).strip():
        raise ValueError('missing identity')
    return str(value).strip()


def team_ids(event):
    competitors = event['competitions'][0]['competitors']
    if len(competitors) != 2:
        raise ValueError('team count')
    ids = [identity(c['team']['id']) for c in competitors]
    if len(set(ids)) != 2:
        raise ValueError('duplicate team identity')
    return ids


def norm(value):
    return re.sub(r'[^a-z0-9]', '', str(value).casefold())


def audit(target, previous, selected, date, cutoff):
    counts = Counter()
    eligible = []
    all_ids = Counter()
    for e in previous:
        try:
            when = timestamp(e['date'])
            if when.astimezone(ET).date() != date - dt.timedelta(days=1) or when >= cutoff:
                counts['prior_outside_time'] += 1
                continue
            eid = identity(e['id'])
            all_ids[eid] += 1
            eligible.append((eid, e))
        except (ValueError, TypeError, KeyError):
            counts['prior_bad_identity_or_time'] += 1
    counts['duplicate_prior_ids'] = sum(n - 1 for n in all_ids.values() if n > 1)
    prior = set()
    for eid, e in eligible:
        if all_ids[eid] != 1:
            continue
        status = e.get('status', {}).get('type', {})
        state, completed = status.get('state'), status.get('completed')
        if state != 'post' or completed is not True:
            counts['prior_not_confirmed_final'] += 1
            if state == 'post' or completed is True:
                counts['prior_ambiguous_completion'] += 1
            continue
        try:
            prior.update(team_ids(e))
            counts['prior_confirmed_final'] += 1
        except (KeyError, IndexError, ValueError, TypeError):
            counts['prior_bad_teams'] += 1
    target_by_id = {}
    for e in target:
        try:
            eid = identity(e['id'])
            target_by_id.setdefault(eid, []).append(e)
        except (KeyError, ValueError, TypeError):
            counts['target_bad_event_id'] += 1
    systemic_uncertainty = any(counts[k] for k in ('prior_bad_identity_or_time', 'duplicate_prior_ids', 'prior_ambiguous_completion', 'prior_bad_teams'))
    for row in selected:
        counts['selected'] += 1
        try:
            events = target_by_id[identity(row['schedule_id'])]
            if len(events) != 1:
                raise ValueError('target identity ambiguous')
            event = events[0]
            ids = team_ids(event)
            prior_for_game = sorted(set(ids) & prior)
            recorded = sorted(identity(x) for x in row['prior_team_ids'])
            if len(prior_for_game) != 1 or recorded != prior_for_game:
                counts['feature_mismatch_or_unresolved'] += 1
                continue
            team = norm(row['lower']['team'])
            competitors = event['competitions'][0]['competitors']
            matches = []
            for c in competitors:
                t = c['team']
                aliases = {norm(t.get(k, '')) for k in ('displayName', 'shortDisplayName', 'location', 'name')} - {''}
                if team and team in aliases:
                    matches.append(identity(t['id']))
            if len(matches) != 1 or type(row['spread_team_prior']) is not bool:
                raise ValueError('spread team ambiguous')
            if row['spread_team_prior'] != (matches[0] in prior_for_game):
                counts['spread_sign_mismatch'] += 1
            elif systemic_uncertainty:
                counts['locally_matched_but_slate_unverifiable'] += 1
            else:
                counts['feature_locally_matched'] += 1
        except (KeyError, IndexError, ValueError, TypeError):
            counts['selected_unverifiable'] += 1
    counts['systemic_prior_uncertainty'] = int(systemic_uncertainty)
    return dict(sorted(counts.items()))


def unpack_read(read, expected_date):
    parsed = urlparse(read['url'])
    if parsed.scheme != 'https' or parsed.netloc != 'site.api.espn.com' or not parsed.path.endswith('/sports/basketball/mens-college-basketball/scoreboard'):
        raise ValueError('unexpected schedule source')
    if parse_qs(parsed.query).get('dates') != [expected_date.strftime('%Y%m%d')]:
        raise ValueError('unexpected schedule date')
    if read.get('status') != 200 or read.get('error'):
        raise ValueError('failed schedule request')
    raw = base64.b64decode(read['body_b64'], validate=True)
    if hashlib.sha256(raw).hexdigest() != read['sha256']:
        raise ValueError('schedule response hash mismatch')
    events = json.loads(raw)['events']
    if not isinstance(events, list):
        raise ValueError('missing event list')
    return events


def run(cohort_path, receipt_path, confirmation=False):
    gate(dt.datetime.now(PT), confirmation)
    cohort = json.loads(Path(cohort_path).read_bytes())
    raw = Path(receipt_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != cohort['receipt_sha256']:
        raise ValueError('cohort receipt hash mismatch')
    receipt = json.loads(gzip.decompress(raw))
    date = dt.date.fromisoformat(cohort['date'])
    if not dt.date(2026, 12, 2) <= date <= dt.date(2026, 12, 15) or cohort.get('pilot_excluded') is not False:
        raise ValueError('not an R803 forward date')
    reads = receipt['reads']
    if len(reads) < 3:
        raise ValueError('incomplete receipt')
    target = unpack_read(reads[0], date)
    previous = unpack_read(reads[1], date - dt.timedelta(days=1))
    cutoff = timestamp(reads[-1]['end'])
    return {'date': date.isoformat(), 'counts': audit(target, previous, cohort['selected'], date, cutoff),
            'limits': 'Feature provenance only; no settlement, execution, source completeness, or edge validation.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cohort')
    parser.add_argument('receipt')
    parser.add_argument('--all-original-and-overlap-gates-confirmed', action='store_true')
    args = parser.parse_args()
    gate(dt.datetime.now(PT), args.all_original_and_overlap_gates_confirmed)
    print(json.dumps(run(args.cohort, args.receipt, args.all_original_and_overlap_gates_confirmed), sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
