"""Optional offline paper adapter; caller must independently authenticate evidence."""
import importlib.util
import math
from pathlib import Path

path = Path(__file__).resolve().parents[1] / 'round_371/paper_batch.py'
spec = importlib.util.spec_from_file_location('paper_batch_382', path)
batch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(batch)


def number(value):
    if isinstance(value, bool):
        raise ValueError('boolean is not a probability')
    n = float(value)
    if not math.isfinite(n):
        raise ValueError('nonfinite probability')
    return n


def input_reason(row):
    try:
        if not .05 < number(row['model_p']) < .95:
            return 'invalid_or_saturated_model_p'
        raw = row.get('model_p_raw')
        if raw is not None and raw != '' and not .05 < number(raw) < .95:
            return 'invalid_or_saturated_raw_p'
        if not 0 < number(row['ask']) < 1:
            return 'invalid_ask'
        for key in ('model_p_capped', 'model_p_saturated'):
            val = row.get(key)
            if val is None or val == '':
                continue
            if str(val).strip().lower() not in ('false', '0', 'no'):
                return 'true_or_ambiguous_probability_flag'
    except (KeyError, TypeError, ValueError, OverflowError):
        return 'invalid_input'
    return None


def grade_batch(items):
    ids = [str(item.get('row', {}).get('game_id') or '') for item in items]
    if any(not x for x in ids) or len(ids) != len(set(ids)):
        raise ValueError('missing or duplicate game ID')
    decisions, scores = [], []
    for item, game_id in zip(items, ids):
        reason = input_reason(item['row'])
        if reason:
            decisions.append({'game_id': game_id, 'reason': reason})
        else:
            result = batch.grade_batch([item])
            decisions.extend(result['decisions'])
            scores.extend(result['scores'])
    return {'decisions': decisions, 'scores': scores}
