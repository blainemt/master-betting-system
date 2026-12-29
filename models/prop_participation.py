"""Future NBA export semantics. No probability fitting or betting admission.

Only schema-tagged exports use these checks. Existing sealed predictions keep
their historical interpretation. Unknown participation never means zero stats.
"""
from copy import deepcopy
from datetime import datetime, timezone
import math
import re

SCHEMA = 'nba_conditional_participation_v1'


def stamp(value):
    value = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    if value.tzinfo is None:
        raise ValueError('timezone required')
    return value.astimezone(timezone.utc)


def evidence(status, rows, feed_at, generated_at):
    """Keep original source data; export creation is not a role observation."""
    return dict(schema=SCHEMA, raw_status=status, source_rows=deepcopy(rows),
                source='ESPN injuries snapshot', feed_asof=feed_at,
                captured_in_export_at=generated_at,
                minutes_observed_at=None, minutes_restriction=None)


def conditional(payload, generated_at):
    """Keep fitted production even when the athlete is excluded/unresolved."""
    return dict(payload, probability_scope='conditional_on_appearance',
                conditional_generated_at=generated_at,
                conditional_forecast=deepcopy(payload))


def review(meta, player, market, *, as_of=None):
    """None means legacy schema; a new-schema receipt always states resolution.

    This narrow semantics check is not round 4's full opportunity/settlement
    review, and technical resolution never grants a calibration certificate.
    Short injury headlines only cause rejection; they cannot restore Active.
    """
    if not meta or 'participation_schema' not in meta:
        return None
    reasons = []
    now = as_of or datetime.now(timezone.utc)
    if isinstance(now, str):
        now = stamp(now)
    if meta.get('participation_schema') != SCHEMA:
        reasons.append('unsupported_participation_schema')
    if not player:
        reasons.append('missing_exact_player_lookup')
    pl = player or {}
    if not pl.get('athlete_id'):
        reasons.append('missing_athlete_id')
    availability_raw = pl.get('participation')
    availability = availability_raw if isinstance(availability_raw, dict) else {}
    m_raw = pl.get('markets', {}).get(market)
    m = m_raw if isinstance(m_raw, dict) else None
    if availability.get('schema') != SCHEMA:
        reasons.append('missing_participation_evidence')
    ages = {}
    for label, value, maximum in (
        ('projection', meta.get('generated'), 24*3600),
        ('availability', availability.get('feed_asof'), 6*3600),
        ('conditional', (m or {}).get('conditional_generated_at'), 24*3600),
    ):
        try:
            age = (now-stamp(value)).total_seconds()
            ages[label] = age
            if not 0 <= age <= maximum:
                reasons.append(label+'_stale_or_future')
        except (ValueError, TypeError):
            ages[label] = None
            reasons.append(label+'_timestamp_missing_or_invalid')
    status = str(availability.get('raw_status') or '').strip().casefold()
    active = {'active', 'available', 'not listed'}
    excluded = {'out', 'inactive', 'suspended', 'doubtful'}
    if status in excluded:
        reasons.append('availability_excluded_not_zero_production')
    elif status not in active:
        reasons.append('availability_unresolved')
    if status != str(pl.get('injury_status') or '').strip().casefold():
        reasons.append('availability_status_mismatch')
    rows = availability.get('source_rows')
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        reasons.append('invalid_availability_source_rows')
        rows = []
    for row in rows:
        source_status = str(row.get('status') or '').strip().casefold()
        if source_status != status:
            reasons.append('availability_sources_conflict')
        athlete = row.get('athlete') or {}
        if athlete.get('id') and str(athlete['id']) != str(pl.get('athlete_id')):
            reasons.append('availability_athlete_id_mismatch')
        # Long comments contain historical statuses. Only a contradictory short
        # headline is a rejection heuristic; do not parse narrative as Active.
        headline = str(row.get('shortComment') or '').casefold()
        uncertain = bool(re.search(r'\b(questionable|doubtful|game.time decision)\b', headline))
        ruled_out = bool(re.search(r'\b(out|inactive|suspended)\b', headline))
        affirmative = bool(re.search(r'\b(available|will play|cleared to play)\b', headline))
        if ((status in excluded and (uncertain or affirmative))
                or (status in active and (uncertain or ruled_out))):
            reasons.append('availability_headline_conflict')
    if not m:
        reasons.append('missing_market_distribution')
    else:
        if m.get('probability_scope') != 'conditional_on_appearance':
            reasons.append('missing_conditional_scope')
        saved = m.get('conditional_forecast')
        if not isinstance(saved, dict) or any(saved.get(k) != m.get(k) for k in ('mean', 'pmf')):
            reasons.append('conditional_forecast_not_bound')
        mu = m.get('mean')
        if not isinstance(mu, (int, float)) or isinstance(mu, bool) or not math.isfinite(mu) or mu <= 0:
            reasons.append('missing_or_nonpositive_conditional_mean')
        pmf = m.get('pmf')
        if (not isinstance(pmf, list) or not pmf
                or not all(isinstance(p, (int, float)) and not isinstance(p, bool)
                           and math.isfinite(p) and p >= 0 for p in pmf)):
            reasons.append('invalid_count_pmf')
        elif not .999 <= math.fsum(pmf) <= 1.000001:
            reasons.append('invalid_count_mass')
        elif len(pmf) == 1 or math.fsum(pmf[1:]) <= 0:
            reasons.append('zero_production_point_mass')
    return dict(schema=SCHEMA, resolved=not reasons, reasons=sorted(set(reasons)),
                probability_scope='conditional_on_appearance', certified=False,
                eligible_for_betting=False, p_win_if_plays=None,
                age_seconds=ages, raw_availability=deepcopy(availability_raw),
                raw_market=deepcopy(m_raw),
                raw_identity={k:pl.get(k) for k in ('display','athlete_id','team','event_id')})
