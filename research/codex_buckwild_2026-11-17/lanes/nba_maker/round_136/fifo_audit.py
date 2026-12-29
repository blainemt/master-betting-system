#!/usr/bin/env python3
"""Finite FIFO identification audit. Synthetic integer units; no market data."""
import itertools
import json
from pathlib import Path


def simulate(q, size, arrival):
    # q existing units, one paper unit if arrived, and enough external units
    # behind to execute the same observed aggressor size in either world.
    queue = ['ahead'] * q + (['paper'] if arrival == 0 else []) + ['behind'] * size
    taken = queue[:size]
    assert len(taken) == size
    return int('paper' in taken)


states = []
for q, size, arrival in itertools.product(range(3), range(1, 4), (0, 2)):
    fill = simulate(q, size, arrival)
    assert fill == int(arrival == 0 and size > q)
    states.append({'ahead': q, 'aggressive_size': size, 'arrival_time': arrival, 'fill': fill})


def bounds(rows):
    values = [r['fill'] for r in rows]
    lower, upper = min(values), max(values)
    return {'lower': lower, 'upper': upper,
            'lower_witness': next(r for r in rows if r['fill'] == lower),
            'upper_witness': next(r for r in rows if r['fill'] == upper)}

result = {'synthetic_states': len(states), 'economic_tests': 0, 'states': states,
          'known_active_unknown_queue': {}, 'unknown_arrival_and_queue': {}}
for size in range(1, 4):
    active = [r for r in states if r['aggressive_size'] == size and r['arrival_time'] == 0]
    all_arrivals = [r for r in states if r['aggressive_size'] == size]
    result['known_active_unknown_queue'][str(size)] = bounds(active)
    result['unknown_arrival_and_queue'][str(size)] = bounds(all_arrivals)
assert len(states) == 18
assert [(result['known_active_unknown_queue'][str(i)]['lower'],
         result['known_active_unknown_queue'][str(i)]['upper']) for i in range(1, 4)] == [(0, 1), (0, 1), (1, 1)]
assert all((v['lower'], v['upper']) == (0, 1) for v in result['unknown_arrival_and_queue'].values())
Path(__file__).with_name('fifo_results.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({k: v for k, v in result.items() if k != 'states'}, indent=2))
