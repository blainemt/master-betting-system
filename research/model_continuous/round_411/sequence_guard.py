"""Offline conservative clock-sequence guard for synthetic paper tests."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_spec = spec_from_file_location('round410_score_guard', Path(__file__).resolve().parent.parent / 'round_410' / 'score_guard.py')
_prior = module_from_spec(_spec)
_spec.loader.exec_module(_prior)


def guarded_scores(rows, *, bootstrap_draws=0, seed=0):
    """Reject count reversals and unresolved same-clock disagreements.

    Stat corrections and stopped-clock events may be real: these are rejected
    for adjudication, not classified as errors. IDs and chronology must be
    authenticated independently; separate batches are not compared.
    """
    result = _prior.guarded_scores(rows, bootstrap_draws=bootstrap_draws, seed=seed)
    legs = {}
    for row in rows:
        legs.setdefault(row['leg_id'], []).append(row)
    for snapshots in legs.values():
        ordered = sorted(snapshots, key=lambda r: (r['period'], -r['seconds']))
        for earlier, later in zip(ordered, ordered[1:]):
            if (earlier['period'], earlier['seconds']) == (later['period'], later['seconds']):
                if earlier['current'] != later['current']:
                    raise ValueError('ambiguous count at identical game clock')
            elif later['current'] < earlier['current']:
                raise ValueError('cumulative count decreases with game clock')
    return result
