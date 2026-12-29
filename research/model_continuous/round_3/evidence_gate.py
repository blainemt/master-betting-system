#!/usr/bin/env python3
"""Research-only chronology/identity checks for one forecast and one quote.

This is not a capture daemon, contract interpreter, settlement grader, or
certification gate. The caller must obtain and independently authenticate the
records. Passing cannot establish that timestamps or contract rules are true.
"""
import math
from datetime import datetime, timezone


def stamp(value):
    if not isinstance(value, str):
        raise ValueError('timestamp_missing')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('timestamp_invalid') from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError('timestamp_timezone_missing')
    return parsed.astimezone(timezone.utc)


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def validate(forecast, quote):
    """Return explicit errors; no outcome, inferred side, or trade is used.

    Contract mapping and public settlement must be independently verified.
    Both records use UTC-aware ISO timestamps and exact event/start identities.
    Each source receipt has a lowercase 64-hex sha256 and received_at.
    """
    errors = []
    try:
        frozen = stamp(forecast.get('frozen_at'))
        start = stamp(forecast.get('start_utc'))
        observed = stamp(quote.get('observed_at'))
        received = stamp(quote.get('received_at'))
        quote_start = stamp(quote.get('start_utc'))
    except ValueError as exc:
        return [str(exc)]
    if not frozen < observed <= received < start:
        errors.append('invalid_forecast_quote_receipt_start_order')
    if quote_start != start:
        errors.append('start_mismatch')
    for key in ('sport', 'event_id'):
        if not forecast.get(key) or forecast.get(key) != quote.get(key):
            errors.append(key + '_mismatch_or_missing')
    if forecast.get('sport') not in ('nba', 'nhl'):
        errors.append('unsupported_sport')
    for key in ('home', 'away', 'model_version'):
        if not isinstance(forecast.get(key), str) or not forecast[key].strip():
            errors.append('forecast_' + key + '_missing')
    if forecast.get('home') == forecast.get('away'):
        errors.append('identical_teams')
    mu, cov = forecast.get('mean'), forecast.get('covariance')
    if (not isinstance(mu, list) or len(mu) != 2 or not all(number(v) and v >= 0 for v in mu)
            or not isinstance(cov, list) or len(cov) != 2
            or any(not isinstance(r, list) or len(r) != 2 or not all(number(v) for v in r) for r in cov)):
        errors.append('invalid_distribution')
    elif (cov[0][1] != cov[1][0] or cov[0][0] <= 0 or cov[1][1] <= 0
          or cov[0][0]*cov[1][1] - cov[0][1]*cov[1][0] <= 0):
        errors.append('invalid_covariance')
    receipts = forecast.get('source_receipts')
    if not isinstance(receipts, list) or not receipts:
        errors.append('source_receipts_missing')
    else:
        for r in receipts:
            if not isinstance(r, dict):
                errors.append('invalid_source_receipt'); continue
            digest = r.get('sha256')
            if not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
                errors.append('invalid_source_hash')
            try:
                if stamp(r.get('received_at')) > frozen:
                    errors.append('source_after_freeze')
            except ValueError:
                errors.append('invalid_source_time')
    for key in ('ticker', 'rules_primary', 'yes_sub_title'):
        if not isinstance(quote.get(key), str) or not quote[key].strip():
            errors.append('quote_' + key + '_missing')
    if quote.get('market') not in ('ML', 'SPREAD', 'TOTAL', 'TEAM_TOTAL'):
        errors.append('invalid_market')
    for side in ('yes', 'no'):
        bid, ask = quote.get(side+'_bid'), quote.get(side+'_ask')
        if not (number(bid) and number(ask) and 0 < bid <= ask < 1):
            errors.append('invalid_' + side + '_book')
        size = quote.get(side+'_ask_size')
        if size is not None and (not number(size) or size < 1):
            errors.append('invalid_' + side + '_ask_size')
    return errors
