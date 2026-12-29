"""Fail-closed admission for *pre-authenticated* candidate rows. No I/O or venue access.

Caller must separately authenticate all fields and attestations against primary sources.
Admission does not imply an executable fill, an edge, or a venue settlement audit.
"""
from datetime import datetime, timezone
import math


def timestamp(s):
    if not isinstance(s, str):
        raise ValueError('missing timestamp')
    dt = datetime.fromisoformat(s.replace('Z', '+00:00'))
    if dt.tzinfo is None:
        raise ValueError('timezone required')
    return dt.astimezone(timezone.utc)


def admit(r, require_forecast=True):
    reasons = []
    if r.get('sport') != 'NBA': reasons.append('sport')
    if r.get('market_kind') != 'full_game_total': reasons.append('market_kind')
    if r.get('side') not in ('yes', 'no'): reasons.append('side')
    for key in ('event_id', 'ticker', 'rule_version', 'settlement_source'):
        if not isinstance(r.get(key), str) or not r[key].strip(): reasons.append(key)
    if r.get('identity_verified') is not True: reasons.append('identity_unverified')
    if r.get('rules_verified') is not True: reasons.append('rules_unverified')
    if r.get('settlement_verified') is not True: reasons.append('settlement_unverified')
    if r.get('result') not in ('yes', 'no'): reasons.append('void_pending_or_invalid')
    for k in ('line', 'ask', 'ask_size'):
        v = r.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v): reasons.append(k)
    if 'ask' not in reasons and not 0 < r['ask'] < 1: reasons.append('ask_range')
    if 'ask_size' not in reasons and r['ask_size'] <= 0: reasons.append('depth')
    try:
        quote, start, settled = (timestamp(r[k]) for k in ('quote_time','start_time','settled_time'))
        if quote >= start: reasons.append('not_pregame')
        if settled <= start: reasons.append('settlement_time')
        if require_forecast:
            frozen = timestamp(r['forecast_frozen_at'])
            if frozen >= quote: reasons.append('forecast_not_prequote')
            p = r.get('forecast_p')
            if isinstance(p,bool) or not isinstance(p,(int,float)) or not math.isfinite(p) or not 0 < p < 1: reasons.append('forecast_p')
            if r.get('forecast_custody_verified') is not True: reasons.append('forecast_custody')
    except (KeyError, ValueError, TypeError, OverflowError):
        reasons.append('timestamp')
    return reasons
