"""Offline stress-screen comparison for synthetic data only.

R139's capture protocol says repeat its positive-edge screen at the stressed
price. R141's scorer instead stresses costs on the original selected set. Both
are informative but answer different questions. This module provides neither
permission nor provenance/settlement validation for any real cohort.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'round_141'))
from grading_primitives import SLOTS, fee, validate


def compare(rows, settlements, slot):
    """Return both reselected and fixed-entry +1c outcomes, not inference."""
    validate(rows, settlements)
    if slot not in SLOTS:
        raise ValueError('unknown scenario')
    fixed, reselected = [], []
    invalid = 0
    original = 0
    for row in rows:
        result = settlements[row['ticker']]
        if result == 'void':
            continue
        y = int(result == 'yes') if slot.endswith('_YES') else int(result == 'no')
        scenario = row['scenarios'][slot]
        p, ask = scenario['p'], scenario['ask']
        chosen = p > ask + fee(ask)
        original += chosen
        stressed = ask + 0.01
        if stressed >= 1:
            invalid += chosen
            continue
        item = (y - stressed - fee(stressed), stressed + fee(stressed))
        if chosen:
            fixed.append(item)
        if p > stressed + fee(stressed):
            reselected.append(item)
    def pack(items):
        return {'selected': len(items), 'roi': (sum(x[0] for x in items) /
                sum(x[1] for x in items)) if items else None}
    return {'original_selected': original, 'invalid_stressed_original': invalid,
            'fixed_entry_stress': pack(fixed), 'rescreened_stress': pack(reselected)}
