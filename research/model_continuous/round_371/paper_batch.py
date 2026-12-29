"""Offline paper scoring adapter. Caller supplies evidence; this does no I/O or polling.

Results remain subject to independent full-rule, timing and provenance review.
This module is not connected to a production or scheduled scorer.
"""
import importlib.util
from pathlib import Path

_path = Path(__file__).resolve().parents[1] / 'round_370' / 'paper_guard.py'
_spec = importlib.util.spec_from_file_location('paper_guard_371', _path)
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)


def grade_batch(items):
    """Return guarded decisions. Reject missing or duplicate game IDs before grading."""
    ids = [str(item.get('row', {}).get('game_id') or '') for item in items]
    if any(not x for x in ids) or len(ids) != len(set(ids)):
        raise ValueError('missing or duplicate game ID')
    decisions = []
    scores = []
    for item, game_id in zip(items, ids):
        score, reason = guard.grade_priced(item['row'], item['summary'], item['market'])
        decisions.append({'game_id': game_id, 'reason': reason})
        if score is not None:
            scores.append(score)
    return {'decisions': decisions, 'scores': scores}
