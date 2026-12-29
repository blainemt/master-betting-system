#!/usr/bin/env python3
"""Offline, conservative additional R140 guard; synthetic tests by default.

No network, cohort or grade files are read. A post-embargo caller must supply
already-authenticated receipt dictionaries and separately enforce the original
protocol, embargo and all other settlement, rule and inference checks.
"""
import base64
import argparse
import datetime as dt
import gzip
import hashlib
import importlib.util
import json
import re
from pathlib import Path
from urllib.parse import urlparse, parse_qs

OLD = Path(__file__).resolve().parent.parent / 'round_141' / 'audit_r140.py'
spec = importlib.util.spec_from_file_location('r141_audit', OLD)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
GATE = dt.datetime(2026, 12, 2, 12, tzinfo=dt.timezone.utc)
COHORT = OLD.parent.parent / 'round_140' / 'cohort.json'
COHORT_SHA256 = 'e2434b945abbc829242957409cc8a68728033f0222f3c168d20fee470d95ea9c'


def extra_checks(row, market_receipt, espn_receipt):
    """Return reasons to reject; an empty list is not complete authentication."""
    try:
        issues = list(old.validate_row(row, market_receipt, espn_receipt))
        body = old.decode(espn_receipt)
        comp = body['header']['competitions'][0]
        entries = comp['competitors']
        if len(entries) != 2:
            return issues + ['expected exactly two competitors']
        names = [entry['team']['abbreviation'] for entry in entries]
        if (not all(isinstance(x, str) and x for x in names)
                or len(set(names)) != 2
                or set(names) != {row['home'], row['away']}):
            issues.append('competitor identity mismatch')
        scores = []
        for entry in entries:
            raw = entry['score']
            if isinstance(raw, bool) or not re.fullmatch(r'\d+', str(raw)):
                raise ValueError('score must be a nonnegative integer')
            scores.append(int(raw))
        if scores[0] == scores[1]:
            issues.append('tied NBA final')
        return issues
    except (KeyError, IndexError, TypeError, ValueError, AssertionError) as exc:
        return [f'invalid receipt or score: {type(exc).__name__}: {exc}']


def rec(obj):
    raw = json.dumps(obj, sort_keys=True).encode()
    return {'body_b64': base64.b64encode(raw).decode(),
            'sha256': hashlib.sha256(raw).hexdigest()}


def fixture(teams=('AWY', 'HME'), scores=('111', '100'), result='yes', status='STATUS_FINAL'):
    row = {'game_id': 'synthetic-1', 'away': 'AWY', 'home': 'HME',
           'market': {'ticker': 'SYNTHETIC', 'threshold': 210.5},
           'y': int(result == 'yes')}
    market = rec({'market': {'ticker': 'SYNTHETIC', 'status': 'finalized', 'result': result}})
    espn = rec({'header': {'id': 'synthetic-1', 'competitions': [{
        'status': {'type': {'name': status, 'completed': True}},
        'competitors': [{'team': {'abbreviation': t}, 'score': s}
                        for t, s in zip(teams, scores)]}]}})
    return row, market, espn


def self_test():
    cases = {
        'valid': (fixture(), False),
        'wrong_team': (fixture(teams=('OTHER', 'HME')), True),
        'duplicate_team': (fixture(teams=('HME', 'HME')), True),
        'tied_final': (fixture(scores=('105', '105'), result='no'), True),
        'negative_score': (fixture(scores=('200', '-1'), result='no'), True),
        'boolean_score': (fixture(scores=(True, '100'), result='no'), True),
        'canceled': (fixture(status='STATUS_CANCELED'), True),
        'result_disagreement': (fixture(result='no'), True),
        'missing_team': (fixture(teams=('AWY',)), True),
    }
    results = {}
    for name, (args, should_reject) in cases.items():
        try:
            original = old.validate_row(*args)
        except (KeyError, IndexError, TypeError, ValueError, AssertionError) as exc:
            original = [f'exception: {type(exc).__name__}']
        improved = extra_checks(*args)
        assert bool(improved) == should_reject, (name, improved)
        results[name] = {'prior_rejected': bool(original),
                         'additional_guard_rejected': bool(improved),
                         'reasons': improved}
    return results


def audit_grade(path):
    # Refuse before touching either the outcome file or the frozen cohort.
    if dt.datetime.now(dt.timezone.utc) < GATE:
        raise SystemExit('EMBARGO: no outcome file read before 2026-12-02 04:00 PT')
    raw = COHORT.read_bytes()
    if hashlib.sha256(raw).hexdigest() != COHORT_SHA256:
        raise ValueError('frozen cohort hash mismatch')
    frozen = json.loads(raw)['rows']
    grade = json.loads(gzip.decompress(Path(path).read_bytes()))
    rows, receipts = grade['rows'], grade['receipts']
    if len(rows) != len(frozen) or len(receipts) != 2 * len(rows):
        raise ValueError('grade row or receipt count mismatch')
    checks = []
    for source, row, market, espn in zip(frozen, rows, receipts[::2], receipts[1::2]):
        if any(row.get(k) != value for k, value in source.items()):
            raise ValueError('frozen row changed or grade order differs')
        murl, eurl = urlparse(market.get('url', '')), urlparse(espn.get('url', ''))
        if (murl.scheme != 'https' or murl.netloc != 'api.elections.kalshi.com'
                or not murl.path.endswith('/markets/' + row['market']['ticker'])
                or eurl.scheme != 'https' or eurl.netloc != 'site.api.espn.com'
                or parse_qs(eurl.query).get('event') != [str(row['game_id'])]):
            raise ValueError('receipt URL does not match frozen game and market')
        if row.get('y') not in (0, 1) or isinstance(row.get('y'), bool):
            checks.append({'game_id': row['game_id'], 'status': 'unresolved'})
            continue
        issues = extra_checks(row, market, espn)
        checks.append({'game_id': row['game_id'], 'status': 'reject' if issues else 'passes_additional_checks',
                       'issues': issues})
    return {'checks': checks, 'note': 'Not a full grading or terms audit; investigate rejects and unresolved cases.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--grade', help='post-gate R140 compressed grade for extra checks')
    args = parser.parse_args()
    result = {'fixtures_are_fabricated': True, 'cases': self_test(),
              'scope': 'Synthetic validation only unless a post-gate grade is supplied.'}
    if args.grade:
        result['grade'] = audit_grade(args.grade)
    print(json.dumps(result,
                     indent=2, sort_keys=True))
