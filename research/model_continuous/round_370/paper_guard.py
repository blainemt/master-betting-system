"""Additional fail-closed checks for the paper CBB scorer, not production."""
import importlib.util
from pathlib import Path

root = Path(__file__).resolve().parents[3]
def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, root / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

grader = _load('cbb_grader_370', 'research/model_continuous/cbb_identity_grader.py')
identity = _load('cbb_identity_370', 'research/model_continuous/round_365/identity_guard.py')
timing = _load('cbb_timing_370', 'research/model_continuous/round_363/timing_guard.py')

def grade_priced(row, summary, market):
    """Apply the existing grader plus stricter checks; a pass still needs review."""
    score, reason = grader.grade(row, summary, market)
    if score is None:
        return None, reason
    if reason != 'priced':
        return None, 'not_priced'
    try:
        if not 0.05 < float(row['model_p']) < 0.95:
            return None, 'saturated_probability_excluded'
        raw = row.get('model_p_raw')
        if raw not in (None, '') and not 0.05 < float(raw) < 0.95:
            return None, 'saturated_raw_probability_excluded'
        if str(row.get('model_p_capped', '')).strip().lower() in ('true', '1', 'yes') or str(row.get('model_p_saturated', '')).strip().lower() in ('true', '1', 'yes'):
            return None, 'flagged_probability_excluded'
        competitors = summary['header']['competitions'][0]['competitors']
        home = next(c['team'] for c in competitors if c['homeAway'] == 'home')
        away = next(c['team'] for c in competitors if c['homeAway'] == 'away')
        issue = identity.identity_reason(row, home, away, market)
        if issue:
            return None, 'strict_identity_' + issue
        issue = timing.timing_reason(row, score, grader.COMMIT_AT)
        if issue:
            return None, issue
        return score, reason
    except (KeyError, TypeError, ValueError, StopIteration, IndexError):
        return None, 'invalid_guard_evidence'
