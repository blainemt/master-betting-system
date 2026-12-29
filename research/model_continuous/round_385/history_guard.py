"""Offline cross-batch paper guard; history completeness is a caller assertion."""
import importlib.util
from pathlib import Path
import re

path = Path(__file__).resolve().parents[1] / 'round_383/receipt_guard.py'
spec = importlib.util.spec_from_file_location('receipt_guard_383', path)
receipt_guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(receipt_guard)
_ID = re.compile(r'[1-9][0-9]*\Z', re.ASCII)


def canonical_id(value):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError('game ID must be a canonical positive decimal string')
    return value


def grade_batch(items, evaluated_at, *, previously_scored_ids):
    """Reject all on overlap; does not verify history completeness or serialize callers."""
    if not isinstance(previously_scored_ids, (list, tuple, set, frozenset)):
        raise ValueError('explicit scored-ID collection required')
    history = [canonical_id(value) for value in previously_scored_ids]
    if len(history) != len(set(history)):
        raise ValueError('duplicate history ID')
    if not isinstance(items, (list, tuple)):
        raise ValueError('batch must be a list or tuple')
    ids = []
    for item in items:
        try:
            ids.append(canonical_id(item['row']['game_id']))
        except (KeyError, TypeError):
            raise ValueError('missing game ID') from None
    if len(ids) != len(set(ids)):
        raise ValueError('duplicate batch ID')
    if set(ids) & set(history):
        raise ValueError('already scored game ID')
    return receipt_guard.grade_batch(items, evaluated_at)
