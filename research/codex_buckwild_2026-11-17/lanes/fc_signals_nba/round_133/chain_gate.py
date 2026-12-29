"""Fail-closed evidence preflight; passing is not evidence of a fill or an edge."""
from datetime import datetime, timedelta
from math import isfinite

FLAGS = ('source_receipt_verified', 'extraction_receipt_verified',
         'identity_verified', 'game_verified', 'assertion_verified',
         'version_link_verified', 'contract_verified', 'settlement_rules_verified',
         'quote_valid_through_decision_verified', 'no_pause_verified',
         'final_settlement_verified')
TIMES = ('published', 'source_receipt', 'extraction_completed', 'decision',
         'known_tip', 'quote_time')


def check(record, lead_minutes):
    reasons = []
    if type(lead_minutes) is not int or lead_minutes not in (90, 30, 5):
        reasons.append('invalid_lead')
    for flag in FLAGS:
        if record.get(flag) is not True:
            reasons.append(flag)
    for name in TIMES:
        value = record.get(name)
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            reasons.append(name + '_missing_or_naive')
    if not any(name + '_missing_or_naive' in reasons for name in TIMES):
        if not record['published'] <= record['source_receipt'] <= record['extraction_completed'] <= record['decision']:
            reasons.append('source_time_order')
        if not record['quote_time'] <= record['decision'] <= record['known_tip']:
            reasons.append('market_time_order')
        if record['decision'] - record['quote_time'] > timedelta(seconds=60):
            reasons.append('quote_too_old')
        if type(lead_minutes) is int and lead_minutes in (90, 30, 5) and record['known_tip'] - record['decision'] < timedelta(minutes=lead_minutes):
            reasons.append('insufficient_lead')
    for name in ('source_id', 'game_id', 'player_id', 'ticker'):
        if not isinstance(record.get(name), str) or not record[name].strip():
            reasons.append('invalid_' + name)
    if record.get('side') not in ('yes', 'no'):
        reasons.append('invalid_side')
    for key, predicate in (('ask', lambda x: 0 < x < 1), ('size', lambda x: x > 0)):
        value = record.get(key)
        if type(value) not in (int, float) or not isfinite(value) or not predicate(value):
            reasons.append('invalid_' + key)
    return {'eligible': not reasons, 'reasons': reasons}
