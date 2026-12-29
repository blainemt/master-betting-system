"""Fail-closed metadata checklist for the existing NCAAB forward look.

No readers, outcome access, look registration, scoring, writes or network.
A pass checks attestations, not the truth of their supporting evidence. A future
scorer must independently enforce this check before opening outcome data.
"""
from datetime import datetime
import re

SAMPLE = 'CBB-CM-2026-12-04-PRESAFE'
PLAN_SHA256 = 'd61501fe306af27794ff924c5d7371ad38ce13e2e833a20b021f60d9f07df9d2'
SEAL_NOT_BEFORE = datetime.fromisoformat('2026-12-11T12:00:00-08:00')
HEX = re.compile(r'^[0-9a-f]{64}$')
REQUIRED_EVIDENCE = ('sample_counts', 'finality', 'all_applicable_seals',
                     'closed_and_sealed_overlap_exclusions', 'quote_and_forecast_custody')


def timestamp(value):
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError('invalid timestamp') from exc
    if parsed.utcoffset() is None:
        raise ValueError('timezone required')
    return parsed


def require_ready(meta, registration, now):
    """Validate outcome-free facts and a registered first look, or raise.

    `meta` is an attested aggregate, not individual game records; 'all_seals'
    includes round 450, Exp 166, r223, and every other applicable seal. Its
    evidence references must resolve to an independently verified audit. The
    preregistration's stronger conditions remain binding. `registration` is a
    caller-verified ledger entry, not self-authenticating proof. Do not call
    this with outcome-bearing data or treat this checklist as authorization.
    """
    allowed_meta = {'sample_id', 'plan_sha256', 'eligible_settled_games',
                    'distinct_pt_game_dates', 'all_eligible_classified',
                    'all_applicable_seals_released', 'overlaps_excluded',
                    'evidence', 'verified_at'}
    allowed_reg = {'sample_id', 'plan_sha256', 'status', 'look_index',
                   'registered_at', 'ledger_evidence'}
    if set(meta) != allowed_meta or set(registration) != allowed_reg:
        raise ValueError('metadata schema mismatch; outcome data not accepted')
    current = timestamp(now)
    verified = timestamp(meta['verified_at'])
    registered = timestamp(registration['registered_at'])
    if current < SEAL_NOT_BEFORE:
        raise ValueError('r223 seal has not reached its release time')
    if meta['sample_id'] != SAMPLE or registration['sample_id'] != SAMPLE:
        raise ValueError('wrong sample')
    if meta['plan_sha256'] != PLAN_SHA256 or registration['plan_sha256'] != PLAN_SHA256:
        raise ValueError('wrong preregistration hash')
    for key, minimum in (('eligible_settled_games', 200), ('distinct_pt_game_dates', 14)):
        if type(meta[key]) is not int or meta[key] < minimum:
            raise ValueError('insufficient eligible sample: ' + key)
    for key in ('all_eligible_classified', 'all_applicable_seals_released', 'overlaps_excluded'):
        if meta[key] is not True:
            raise ValueError('missing gate: ' + key)
    evidence = meta['evidence']
    if not isinstance(evidence, dict) or set(evidence) != set(REQUIRED_EVIDENCE):
        raise ValueError('incomplete evidence categories')
    for reference in evidence.values():
        if not isinstance(reference, dict) or set(reference) != {'reference', 'sha256'}:
            raise ValueError('evidence reference and digest required')
        if not isinstance(reference['reference'], str) or not reference['reference'].strip() or not isinstance(reference['sha256'], str) or not HEX.fullmatch(reference['sha256']):
            raise ValueError('invalid evidence reference or digest')
    if registration['status'] != 'REGISTERED_BEFORE_SCORE' or type(registration['look_index']) is not int or registration['look_index'] != 1:
        raise ValueError('first scored look must be registered')
    if not isinstance(registration['ledger_evidence'], str) or not registration['ledger_evidence'].strip():
        raise ValueError('ledger evidence required')
    if not (SEAL_NOT_BEFORE <= verified <= registered <= current):
        raise ValueError('invalid verification or registration ordering')
    return True
