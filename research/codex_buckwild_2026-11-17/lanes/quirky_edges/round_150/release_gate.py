"""Synthetic evidence gate; no cohort loader, network, settlement client or scoring.

The caller must establish custody, official source, terms and the completeness of
expected identifiers independently. This module does not authorize pre-gate reads.
"""
from datetime import datetime, timezone

RELEASE = datetime(2027, 1, 7, 20, 0, tzinfo=timezone.utc)

class GateError(ValueError):
    pass

def _validate(now, expected_ids, settlements):
    """Pure helper: injectable time only for synthetic tests, never a data loader."""
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise GateError('timezone-aware clock required')
    if now.astimezone(timezone.utc) < RELEASE:
        raise GateError('original embargo has not expired')
    if not isinstance(expected_ids, (list, tuple)) or not expected_ids:
        raise GateError('expected identifiers missing')
    if any(not isinstance(x, str) or not x.strip() or x != x.strip() for x in expected_ids):
        raise GateError('invalid expected identifier')
    if len(expected_ids) != len(set(expected_ids)):
        raise GateError('duplicate expected identifier')
    if not isinstance(settlements, (list, tuple)):
        raise GateError('settlements missing')
    indexed = {}
    for row in settlements:
        if not isinstance(row, dict):
            raise GateError('invalid settlement record')
        key = row.get('id')
        if not isinstance(key, str) or not key.strip() or key != key.strip():
            raise GateError('invalid settlement identifier')
        if key in indexed:
            raise GateError('duplicate settlement identifier')
        indexed[key] = row
    if set(expected_ids) != set(indexed):
        raise GateError('settlement coverage mismatch')
    result = {'binary': [], 'void_refund': [], 'manual_review': []}
    for key in expected_ids:
        row = indexed[key]
        if row.get('terminal') is not True:
            raise GateError('all selected markets must be terminal')
        if row.get('rules_authenticated') is not True:
            raise GateError('all selected rules require authentication')
        kind = row.get('resolution')
        if kind == 'binary_yes' or kind == 'binary_no':
            result['binary'].append(key)
        elif kind == 'void_refund':
            result['void_refund'].append(key)
        else:
            result['manual_review'].append(key)
    result['ready_for_binary_review'] = not result['manual_review']
    return result

def validate_after_release(expected_ids, settlements):
    """Use the real UTC clock; passing flags is not proof of authentication."""
    return _validate(datetime.now(timezone.utc), expected_ids, settlements)
