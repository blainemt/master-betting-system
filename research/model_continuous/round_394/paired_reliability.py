"""Offline arithmetic only; caller must authenticate eligibility and custody."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_spec = spec_from_file_location('round393_reliability', Path(__file__).resolve().parent.parent / 'round_393' / 'reliability.py')
_module = module_from_spec(_spec)
_spec.loader.exec_module(_module)


def paired_reliability(rows):
    """Add matched-ask summaries to the all-snapshot reliability cells.

    A supplied ask is assumed paired by the caller. This function checks values,
    not quote timestamps, deduplication, model custody, or outcome provenance.
    """
    all_cells = _module.reliability(rows)  # Validate every row before filtering.
    priced = [row for row in rows if 'ask' in row]
    matched = _module.reliability(priced) if priced else []
    by_key = {(x['sport'], x['market'], x['cell']): x for x in matched}
    results = []
    for cell in all_cells:
        key = (cell['sport'], cell['market'], cell['cell'])
        m = by_key.get(key)
        results.append({
            'sport': key[0], 'market': key[1], 'cell': key[2],
            'all': {k: cell[k] for k in ('n', 'n_games', 'mean_clock', 'mean_ignore', 'hit_rate')},
            'matched_ask': {
                'n': m['n'] if m else 0,
                'n_games': m['n_games'] if m else 0,
                'mean_clock': m['mean_clock'] if m else None,
                'mean_ignore': m['mean_ignore'] if m else None,
                'mean_ask': m['mean_ask'] if m else None,
                'hit_rate': m['hit_rate'] if m else None,
            },
        })
    return results
