"""Read-only, fail-closed consumer of the independent calibration board.

This release has no operational certificates. Diagnostic flags, empirical rates,
coherent complements and legacy p fields cannot issue one. No execution imports.
"""
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMA = 'selected_probability_registry_v2'


def instant(value):
    t = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    if t.tzinfo is None:
        raise ValueError('timezone required')
    return t.astimezone(timezone.utc)


def enabled():
    try:
        activation=json.loads((HERE/'activation.json').read_text())
        pointer=json.loads((HERE/'current.json').read_text())
        return activation['enabled'] is True and activation.get('version') == pointer.get('version')
    except (OSError, ValueError, KeyError, TypeError):
        return True  # missing switch never restores legacy admission


def current():
    # Re-read on each boundary: deleting/corrupting a snapshot must invalidate it
    # even in an already-imported process. No forever cache of a certificate.
    pointer = json.loads((HERE/'current.json').read_text())
    path = (HERE/pointer['path']).resolve()
    if not path.is_relative_to((HERE/'versions').resolve()):
        raise ValueError('registry path outside versions')
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != pointer['sha256']:
        raise ValueError('registry checksum mismatch')
    r = json.loads(payload)
    if r['schema'] != SCHEMA or r['version'] != pointer['version']:
        raise ValueError('registry version mismatch')
    for source in r['bundled_evidence']:
        evidence = (HERE/source['path']).resolve()
        if not evidence.is_relative_to((HERE/'versions').resolve()):
            raise ValueError('evidence outside release')
        if hashlib.sha256(evidence.read_bytes()).hexdigest() != source['sha256']:
            raise ValueError('corrupt bundled evidence')
    return r


def market_of(row):
    s = str(row.get('market') or row.get('stat') or row.get('kind') or '')
    return s.removeprefix('PROP:').removeprefix('player_').lower()


def scope(row, route):
    # No inferred period, source version, settlement rule, or YES/NO direction.
    return {k: row.get(k) for k in ('model_version', 'probability_source_kind',
            'population', 'period', 'settlement', 'selection_policy',
            'line_distance_band', 'availability_policy')} | dict(
            route=route, sport=row.get('sport') or row.get('league'),
            market=market_of(row), side=row.get('selection') or row.get('side'),
            venue=row.get('venue') or row.get('book'))


def offer_origin(row):
    label = str(row.get('line_source') or '') + ' ' + str(row.get('flags') or '')
    if 'model line only' in label or row.get('population') == 'synthetic_fixed_rung':
        return 'model_only_strike'
    if 'book line' in label or row.get('population') == 'reference_book_strike':
        return 'reference_book_strike'
    evidence = row.get('offer_evidence')
    if not isinstance(evidence, dict):
        return 'unknown_offer_origin'
    return evidence.get('origin') or 'unknown_offer_origin'


def row_reasons(row, route, asof):
    reasons = []
    s = scope(row, route)
    for k, v in s.items():
        if v in (None, '', 'unknown', 'unversioned'):
            reasons.append('missing_scope:'+k)
    if s['probability_source_kind'] not in ('pure_model', 'market_blend', 'market_only'):
        reasons.append('unsupported_probability_source_kind')
    required = row.get('registry_required_selection_policy')
    if required and s['selection_policy'] != required:
        reasons.append('selection_policy_does_not_match_builder')
    venue = str(s['venue']).lower()
    origin = offer_origin(row)
    e = row.get('offer_evidence') or {}
    if venue == 'dabble':
        if origin not in ('independent_dabble_app_receipt',):
            reasons.append('unverified_dabble_offer_origin:'+origin)
        if not all(e.get(k) for k in ('receipt_id', 'receipt_sha256', 'captured_at', 'native_player_id', 'native_event_id', 'period')):
            reasons.append('missing_independent_offer_receipt')
        if e.get('line') != row.get('line') or e.get('side') != s['side']:
            reasons.append('offer_line_or_side_mismatch')
        if e.get('line_type') != 'normal' or e.get('adjusted') is not False or not e.get('payout_evidence'):
            reasons.append('unknown_normal_adjusted_or_payout_evidence')
        if s['population'] != 'actual_dabble_normal_offer':
            reasons.append('synthetic_or_proxy_to_offered_transfer_forbidden')
    elif venue == 'kalshi':
        if s['population'] != 'exact_kalshi_contract':
            reasons.append('synthetic_or_proxy_to_offered_transfer_forbidden')
        if not row.get('ticker') and not row.get('kalshi_ticker'):
            reasons.append('missing_native_contract')
        if not all(e.get(k) for k in ('receipt_id', 'receipt_sha256', 'captured_at', 'contract_rules_sha256')):
            reasons.append('missing_native_contract_receipt_or_rules')
    else:
        reasons.append('unsupported_delivery_venue')
    capture = e.get('captured_at')
    try:
        if not 0 <= (asof-instant(capture)).total_seconds() <= 900:
            reasons.append('stale_or_future_quote')
    except (ValueError, TypeError):
        reasons.append('missing_quote_time')
    try:
        if not instant(row['projection_at']) <= instant(capture) <= asof < instant(row['start_utc']):
            reasons.append('projection_capture_start_chronology')
    except (KeyError, ValueError, TypeError):
        reasons.append('missing_projection_or_start_time')
    a = row.get('availability_evidence') or {}
    if a.get('status') != 'confirmed' or not a.get('receipt_id'):
        reasons.append('unsupported_availability')
    try:
        if not 0 <= (asof-instant(a['captured_at'])).total_seconds() <= 900:
            reasons.append('stale_or_future_availability')
    except (KeyError, ValueError, TypeError):
        reasons.append('missing_availability_time')
    # Integer thresholds require explicit push/void semantics, never a complement
    # of a conditional win rate. This zero-certificate release supports neither.
    if isinstance(row.get('line'), (int, float)) and float(row['line']).is_integer():
        if s['settlement'] not in ('kalshi_gt_integer_binary',):
            reasons.append('integer_push_void_population_unsupported')
    return reasons


def annotate(row, route, asof=None, raw_field='p', registry=None):
    out = dict(row)
    raw = row.get('comparator_probabilities', {}).get(raw_field, row.get(raw_field))
    out.update(raw_probability=raw, registry_calibrated_probability=None,
               registry_lower_bound=None, registry_uncertainty=None,
               registry_source_version=row.get('model_version'), registry_input_field=raw_field,
               registry_probability_source=row.get('probability_source') or row.get('probability_provenance') or row.get('model_source'),
               registry_scope=scope(row, route), registry_route=route,
               registry_version=None, registry_cell_id=None, registry_certified=False,
               real_ticket_eligible=False, delivery_probability=None,
               registry_status='unsupported', registry_diagnostic_probability=None)
    reasons = []
    try:
        now = instant(asof or datetime.now(timezone.utc))
        r = registry if registry is not None else current()
        out['registry_version'] = r['version']
        if r['schema'] != SCHEMA:
            reasons.append('unsupported_registry_schema')
        if not instant(r['training_grades_before']) < instant(r['evaluation_start']):
            reasons.append('training_overlaps_evaluation')
        if not instant(r['published_at']) < instant(r['evaluation_start']):
            reasons.append('publication_not_before_evaluation')
        if not instant(r['evaluation_start']) <= now < instant(r['valid_until']):
            reasons.append('registry_expired_or_evaluation_not_started')
        if r.get('training_max_grade_at') and not instant(r['training_max_grade_at']) < instant(r['training_grades_before']):
            reasons.append('training_contains_late_grades')
        if r['operational_certificates']:
            # No issuance authority is introduced alongside this integration.
            # Future promotion requires a separately audited release/protocol.
            reasons.append('unauthorized_certificate_in_zero_certificate_release')
        reasons += row_reasons(row, route, now)
        reasons.append('no_operational_certificate_for_exact_selected_policy_scope')
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError) as exc:
        reasons.append('registry_unavailable:'+type(exc).__name__)
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw) or not 0 < raw < 1:
        reasons.insert(0, 'invalid_raw_probability')
    if not enabled():
        reasons.insert(0, 'activation_disabled_fail_closed')
    out['registry_reasons'] = list(dict.fromkeys(reasons))
    out['registry_reason'] = out['registry_reasons'][0]
    out['probability_label'] = 'UNSUPPORTED · raw model diagnostic only; no certified probability'
    return out


def review_pool(rows, route, asof=None, raw_field='p', operative_fields=('p',), registry=None):
    accepted, rejected = [], []
    if registry is None:
        try: registry = current()
        except (OSError, ValueError, KeyError, TypeError): pass
    for row in rows:
        r = annotate(row, route, asof, raw_field, registry)
        r['comparator_probabilities'] = dict(row.get('comparator_probabilities') or {})
        for field in operative_fields:
            r['comparator_probabilities'].setdefault(field, row.get(field))
            r[field] = r['registry_calibrated_probability'] if r['real_ticket_eligible'] else None
        (accepted if r['real_ticket_eligible'] else rejected).append(r)
    return accepted, rejected


def ticket_math(legs, price_field='price', retention=1.):
    """Marginal independence scenario only; prices never imply a combo quote."""
    ps = [r.get('registry_calibrated_probability') for r in legs]
    valid = bool(ps) and all(isinstance(p, (int, float)) and not isinstance(p, bool) and math.isfinite(p) and 0 <= p <= 1 for p in ps)
    return dict(calibrated_hit_independence=math.prod(ps) if valid else None,
                dependence_free_bounds=[max(0.,sum(ps)-len(ps)+1),min(ps)] if valid else None,
                certified_joint_probability=None, executable_multiplier=None,
                calibrated_ev_per_dollar=None,
                assumption='Independence scenario only; unknown joint probability and executable combo price')


def require_ticket(document, asof=None, registry=None):
    legs = document.get('legs') or []
    if not legs:
        raise ValueError('NO_CERTIFIED_TICKET:empty_ticket')
    reviewed = [annotate(r, r.get('registry_route', 'kalshi_ticket'), asof, registry=registry) for r in legs]
    if any(not r['real_ticket_eligible'] for r in reviewed):
        raise ValueError('NO_CERTIFIED_TICKET:'+reviewed[0]['registry_reason'])
    return dict(document, legs=reviewed, registry_ticket_math=ticket_math(reviewed))
