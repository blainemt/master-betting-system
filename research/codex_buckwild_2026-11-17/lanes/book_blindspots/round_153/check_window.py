#!/usr/bin/env python3
"""Check the maximum calendar dates in the already-registered F23-F25 window.

This does not access market data or outcomes and cannot change the protocol.
"""
from datetime import date, timedelta

start = date.fromisoformat('2026-11-26')
end = date.fromisoformat('2026-12-10')
registered_minimum = 30
assert end >= start
inclusive = (end - start).days + 1
assert start + timedelta(days=inclusive - 1) == end
assert inclusive == 15
assert inclusive < registered_minimum
print(f'discovery window: {start} through {end} PT, inclusive')
print(f'maximum distinct calendar dates: {inclusive}')
print(f'preregistered minimum: {registered_minimum} dates')
print(f'minimum dates missing even under perfect daily coverage: {registered_minimum - inclusive}')
print('Result: all F23-F25 discovery inference date gates are mathematically infeasible.')
print('No market, cohort, outcome, or settlement data accessed.')
