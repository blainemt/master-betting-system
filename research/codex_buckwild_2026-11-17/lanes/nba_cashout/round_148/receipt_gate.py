#!/usr/bin/env python3
"""Offline internal-consistency gate; passing does not establish economic eligibility."""
import base64
import binascii
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import sys


def _time(value):
    if not isinstance(value, str):
        raise ValueError('timestamp is not a string')
    t = datetime.fromisoformat(value)
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError('timestamp lacks timezone')
    return t.astimezone(timezone.utc)


def check(expected, reads, limit_seconds):
    """Return failures and span. expected: [[ticker, endpoint], ...].

    Fields are the frozen observers' receipt fields. Caller supplies roster and
    applicable timing limit; this function deliberately does not infer either.
    """
    if (not isinstance(limit_seconds, (int, float)) or isinstance(limit_seconds, bool)
            or not math.isfinite(limit_seconds) or limit_seconds <= 0):
        raise ValueError('limit_seconds must be finite and positive')
    if not isinstance(expected, list) or not expected:
        raise ValueError('expected identities must be a nonempty list')
    if not isinstance(reads, list):
        raise ValueError('reads must be a list')
    def identity(item):
        if (not isinstance(item, (list, tuple)) or len(item) != 2
                or any(not isinstance(s, str) or not s for s in item)):
            raise ValueError('invalid expected identity')
        return tuple(item)
    wanted = Counter(identity(item) for item in expected)
    problems, found, times = [], Counter(), []
    for i, rec in enumerate(reads):
        if not isinstance(rec, dict):
            problems.append(f'{i}: receipt is not an object')
            continue
        ticker, endpoint = rec.get('ticker'), rec.get('endpoint')
        if not isinstance(ticker, str) or not ticker or not isinstance(endpoint, str) or not endpoint:
            problems.append(f'{i}: invalid identity')
        else:
            found[(ticker, endpoint)] += 1
        if type(rec.get('http_status')) is not int or rec['http_status'] != 200 or rec.get('error'):
            problems.append(f'{i}: HTTP error or non-200')
        try:
            encoded = rec['body_base64']
            if not isinstance(encoded, str):
                raise ValueError('body is not text')
            body = base64.b64decode(encoded, validate=True)
            digest = rec['sha256']
            if not isinstance(digest, str) or hashlib.sha256(body).hexdigest() != digest:
                raise ValueError('digest mismatch')
        except (KeyError, ValueError, TypeError, binascii.Error):
            problems.append(f'{i}: invalid body or digest')
        try:
            start, end = _time(rec['start']), _time(rec['end'])
            if end <= start:
                raise ValueError('nonpositive interval')
            times.extend([start, end])
        except (KeyError, ValueError, TypeError, OverflowError):
            problems.append(f'{i}: invalid time interval')
    if found != wanted:
        problems.append('receipt identity multiplicities differ from expected')
    span = (max(times) - min(times)).total_seconds() if times else None
    if span is None:
        problems.append('no valid intervals')
    elif max(times) - min(times) > timedelta(seconds=limit_seconds):
        problems.append('frame span exceeds limit')
    return {'pass_internal_checks': not problems, 'problems': problems,
            'expected_count': sum(wanted.values()), 'observed_count': len(reads),
            'span_seconds': span,
            'scope': 'receipt consistency only; no price, finality, execution or outcome certification'}


def main():
    data = json.load(sys.stdin)
    result = check(data['expected'], data['reads'], data['limit_seconds'])
    print(json.dumps(result, sort_keys=True))
    return 0 if result['pass_internal_checks'] else 1


if __name__ == '__main__':
    sys.exit(main())
