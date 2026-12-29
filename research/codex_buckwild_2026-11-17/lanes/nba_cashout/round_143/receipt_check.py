#!/usr/bin/env python3
"""Offline R140-shaped receipt custody check, not an economic or settlement grader.

Caller supplies the independently frozen expected pairs and capture frame. No I/O.
A positive result checks only the conditions documented here, not provenance,
clock accuracy, price availability, execution, settlement, or trading eligibility.
"""
import base64
import binascii
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from urllib.parse import quote, urlsplit

HOST = 'api.elections.kalshi.com'
PREFIX = '/trade-api/v2/markets/'


def time_utc(value):
    if not isinstance(value, str):
        raise ValueError('invalid timestamp')
    t = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError('timestamp requires timezone')
    return t.astimezone(timezone.utc)


def check_frame(expected_pairs, reads, declared_skew_s, run_start, nominal_slot):
    reasons = set()
    if (not isinstance(expected_pairs, list) or not expected_pairs or
            any(not isinstance(p, (list, tuple)) or len(p) != 2 or
                not isinstance(p[0], str) or not p[0] or p[1] not in ('market', '/orderbook')
                for p in expected_pairs)):
        return {'valid': False, 'reasons': ['invalid_expectations']}
    expected = [tuple(p) for p in expected_pairs]
    if len(set(expected)) != len(expected):
        return {'valid': False, 'reasons': ['duplicate_expectations']}
    if not isinstance(reads, list):
        return {'valid': False, 'reasons': ['invalid_reads']}
    actual, times, starts = [], [], []
    for read in reads:
        if not isinstance(read, dict):
            reasons.add('invalid_read')
            continue
        ticker, endpoint = read.get('ticker'), read.get('endpoint')
        if not isinstance(ticker, str) or not ticker or endpoint not in ('market', '/orderbook'):
            reasons.add('invalid_pair')
            continue
        actual.append((ticker, endpoint))
        try:
            u = urlsplit(read.get('url', ''))
            suffix = '' if endpoint == 'market' else endpoint
            if (u.scheme != 'https' or u.netloc != HOST or u.query or u.fragment or
                    u.path != PREFIX + quote(ticker, safe='') + suffix):
                reasons.add('url_mismatch')
        except (TypeError, ValueError):
            reasons.add('url_mismatch')
        if read.get('http_status') != 200 or read.get('error') is not None:
            reasons.add('http_error')
        try:
            raw = base64.b64decode(read['body_base64'], validate=True)
            if hashlib.sha256(raw).hexdigest() != read.get('sha256'):
                reasons.add('hash_mismatch')
            body = json.loads(raw)
            if not isinstance(body, dict):
                reasons.add('invalid_body')
            else:
                identities = []
                if 'ticker' in body:
                    identities.append(body['ticker'])
                if 'market' in body:
                    if not isinstance(body['market'], dict):
                        reasons.add('invalid_body')
                    elif 'ticker' in body['market']:
                        identities.append(body['market']['ticker'])
                if any(identity != ticker for identity in identities):
                    reasons.add('body_ticker_mismatch')
        except (KeyError, TypeError, ValueError, binascii.Error, UnicodeError):
            reasons.add('invalid_body_or_encoding')
        try:
            start, end = time_utc(read['start']), time_utc(read['end'])
            if end < start:
                reasons.add('reversed_time')
            starts.append(start)
            times.extend((start, end))
        except (KeyError, TypeError, ValueError, OverflowError):
            reasons.add('invalid_time')
    if Counter(actual) != Counter(expected):
        reasons.add('pair_mismatch')
    span = (max(times) - min(times)).total_seconds() if times else None
    if (isinstance(declared_skew_s, bool) or not isinstance(declared_skew_s, (int, float)) or
            not math.isfinite(declared_skew_s) or span is None or abs(declared_skew_s - span) > 0.000001):
        reasons.add('skew_mismatch')
    try:
        run_offset = (time_utc(run_start) - time_utc(nominal_slot)).total_seconds()
        frame_offset = (min(starts) - time_utc(nominal_slot)).total_seconds() if starts else None
    except (TypeError, ValueError, OverflowError):
        reasons.add('invalid_run_or_slot_time')
        run_offset = frame_offset = None
    return {'valid': not reasons, 'reasons': sorted(reasons), 'run_offset_s': run_offset,
            'frame_start_offset_s': frame_offset, 'span_s': span}
