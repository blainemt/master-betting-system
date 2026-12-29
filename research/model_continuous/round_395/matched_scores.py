"""Offline paper arithmetic; callers must establish row eligibility and custody."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_spec = spec_from_file_location('round392_paired_scores', Path(__file__).resolve().parent.parent / 'round_392' / 'paired_scores.py')
_scorer = module_from_spec(_spec)
_spec.loader.exec_module(_scorer)


def matched_scores(rows, *, bootstrap_draws=0, seed=0):
    """Score all snapshots and, separately, the same-row matched ask subset.

    Each interval resamples the games in its own subset; the all-row and
    matched-ask bootstrap streams use seed and seed + 1 respectively.
    intervals across subsets are not a joint or simultaneous confidence band.
    A one-game subset gets a point estimate and no interval. A missing ask is
    an absent field, never an imputed quote. This function does not authenticate
    quotes, timestamps, exposure, deduplication, outcomes or model provenance.
    """
    if isinstance(bootstrap_draws, bool) or not isinstance(bootstrap_draws, int) or bootstrap_draws < 0:
        raise ValueError('bootstrap_draws must be a nonnegative integer')
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError('seed must be an integer')
    if not isinstance(rows, (list, tuple)) or not rows or not all(isinstance(r, dict) for r in rows):
        raise ValueError('rows must be a nonempty list or tuple of dictionaries')

    all_rows = [{k: v for k, v in row.items() if k != 'ask'} for row in rows]
    priced = [row for row in rows if 'ask' in row]

    def score(subset, subset_seed):
        # Validate before deciding whether bootstrap is computationally possible.
        point = _scorer.paired_scores(subset, seed=subset_seed)
        if bootstrap_draws and point['n_games'] >= 2:
            return _scorer.paired_scores(subset, bootstrap_draws=bootstrap_draws, seed=subset_seed)
        return point

    all_result = score(all_rows, seed)
    priced_result = score(priced, seed + 1) if priced else None
    return {'all': all_result, 'matched_ask': priced_result}
