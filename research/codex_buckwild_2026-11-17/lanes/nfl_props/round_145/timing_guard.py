#!/usr/bin/env python3
"""Offline advisory only. No network, no collector invocation and no cohort reads."""
from datetime import datetime, timedelta, timezone
from math import isfinite


def instant(value):
    if not isinstance(value, str):
        raise ValueError('timestamp must be an ISO string')
    t = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError('timestamp must include an offset')
    return t.astimezone(timezone.utc)


def evaluate(x):
    """Return all rejection reasons; passing never authorizes a capture.

    Caller must independently validate source independence, identities, first-manifest
    inventory and the clock bound; booleans are attestations, not proofs.
    """
    try:
        expected = x['expected']
        a, b = x['espn'], x['other']
        reasons = []
        for side in ('event_id', 'away', 'home'):
            if not isinstance(expected.get(side), str) or not expected[side].strip():
                reasons.append('invalid_expected_identity')
        if expected.get('away') == expected.get('home'):
            reasons.append('colliding_teams')
        if a.get('event_id') != expected.get('event_id'):
            reasons.append('event_id_mismatch')
        if any(s.get('away') != expected.get('away') or s.get('home') != expected.get('home') for s in (a, b)):
            reasons.append('team_mismatch')
        if not isinstance(b.get('external_game_id'), str) or not b['external_game_id'].strip():
            reasons.append('missing_external_game_id')
        if a.get('time_valid') is not True:
            reasons.append('time_not_valid')
        if x.get('sources_independent_and_verified') is not True:
            reasons.append('source_independence_unverified')
        if x.get('first_manifest_inventory_verified') is not True:
            reasons.append('manifest_inventory_unverified')
        if x.get('prior_manifest_exists') is not False:
            reasons.append('prior_or_unknown_manifest')
        if x.get('schedule_changed_since_manifest') is not False:
            reasons.append('changed_or_unknown_schedule')
        end, ta, tb = instant(x['listing_end']), instant(a['observed_at']), instant(b['observed_at'])
        ka, kb = instant(a['kickoff']), instant(b['kickoff'])
        for name, t in (('espn', ta), ('other', tb)):
            age = end - t
            if age < timedelta(0) or age > timedelta(hours=24):
                reasons.append(name + '_schedule_not_timely')
        if ka != kb:
            reasons.append('kickoff_mismatch')
        uncertainty = x['clock_uncertainty_seconds']
        if isinstance(uncertainty, bool) or not isinstance(uncertainty, (int, float)) or not isfinite(uncertainty) or uncertainty < 0:
            raise ValueError('invalid clock uncertainty')
        if ka <= end + timedelta(minutes=10, seconds=uncertainty) or kb <= end + timedelta(minutes=10, seconds=uncertainty):
            reasons.append('within_conservative_cutoff')
        return {'pass': not reasons, 'reasons': reasons}
    except (KeyError, TypeError, ValueError, OverflowError):
        return {'pass': False, 'reasons': ['malformed_input']}
