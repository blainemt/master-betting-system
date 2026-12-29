"""Offline scoring arithmetic, not an eligibility or production interface."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_root = Path(__file__).resolve().parent.parent
_reliability = _load('round393_reliability', _root / 'round_393' / 'reliability.py')
_scores = _load('round395_matched_scores', _root / 'round_395' / 'matched_scores.py')


def stratified_scores(rows, *, bootstrap_draws=0, seed=0):
    """Return pooled and sport/market scores with matched-ask subsets.

    Rows follow the round 393 reliability and round 395 scoring schemas. A
    caller must establish timing, selection, custody and outcome authenticity,
    and deduplicate. Stratum intervals are marginal, not simultaneous. Sorted
    strata get seed+2, seed+4, ...; each matched subset uses one more than its
    all-row seed, per round 395. Seeds are reproducible for the same stratum set;
    adding an earlier-sorting stratum changes the later strata's seeds.
    """
    _reliability.reliability(rows)  # Validate every row before any split.
    pooled = _scores.matched_scores(rows, bootstrap_draws=bootstrap_draws, seed=seed)
    groups = {}
    for row in rows:
        groups.setdefault((row['sport'], row['market']), []).append(row)
    strata = []
    for index, ((sport, market), subset) in enumerate(sorted(groups.items())):
        result = _scores.matched_scores(subset, bootstrap_draws=bootstrap_draws,
                                        seed=seed + 2 * (index + 1))
        strata.append({'sport': sport, 'market': market, **result})
    return {'pooled': pooled, 'strata': strata}
