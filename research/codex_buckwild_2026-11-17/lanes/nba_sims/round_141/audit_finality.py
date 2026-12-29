#!/usr/bin/env python3
"""Offline, synthetic test of the unchanged R140 grader's game-finality guard.

No network, no real settlements, no edits to the frozen R140 files. Outputs only
inside this round. Fixtures are deliberately not representations of real games.
"""
import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

HERE = Path(__file__).resolve().parent
TARGET = HERE.parent / 'round_140' / 'grade.py'
spec = importlib.util.spec_from_file_location('frozen_grader', TARGET)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

class FutureDateTime(dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 3, 12, tzinfo=tz)

results = {}
run_dir = HERE / ('fixture_run_' + uuid4().hex[:12])
run_dir.mkdir()
for case, state, label, completed in [
    ('normal', 'post', 'STATUS_FINAL', True),
    ('postponed', 'post', 'STATUS_POSTPONED', True),
    ('abandoned', 'post', 'STATUS_CANCELED', True),
    ('in_progress', 'in', 'STATUS_IN_PROGRESS', False),
]:
    target = run_dir / case
    target.mkdir(exist_ok=False)
    blob = b'synthetic-fixture-not-a-market-receipt'
    (target / 'receipt.json.gz').write_bytes(blob)
    digest = hashlib.sha256(blob).hexdigest()
    sample = {'ticker': 'SYNTHETIC', 'event_id': 'fixture-game', 'mid': .5,
              'yes_ask': .51, 'no_ask': .51, 'p_sim': .55,
              'p_adjusted': .53, 'adjusted_screen': []}
    (target / 'summary.json').write_text(json.dumps({'selections': [sample], 'clock_valid': True, 'receipt_sha256': digest}))
    (target / 'verification.json').write_text(json.dumps({'receipt_sha256': digest, 'result': 'PASS'}))
    def fake_get(url):
        if 'scoreboard' in url:
            return {'events': [{'id': 'fixture-game', 'competitions': [{'status': {'type': {'completed': completed, 'state': state, 'name': label}}}]}]}
        return {'market': {'ticker': 'SYNTHETIC', 'status': 'settled', 'result': 'yes', 'settlement_value_dollars': '1.00'}}
    with patch.object(g, 'P', target), patch.object(g, 'get', fake_get), patch.object(g, 'committed', lambda path: 'synthetic'), patch.object(g.dt, 'datetime', FutureDateTime):
        try:
            g.main()
            accepted, error = True, None
        except Exception as exc:
            accepted, error = False, f'{type(exc).__name__}: {exc}'
    results[case] = {'status': label, 'completed': completed, 'accepted': accepted, 'error': error}
assert results['normal']['accepted'] and not results['in_progress']['accepted']
assert results['postponed']['accepted'] and results['abandoned']['accepted']
output = {'fixture_only': True, 'network_used': False, 'frozen_grader_sha256': hashlib.sha256(TARGET.read_bytes()).hexdigest(),
          'finding': 'completed=true alone allows abnormal labels through the game guard; synthetic test does not assert provider behavior or actual game status', 'cases': results}
(HERE / 'finality_audit.json').write_text(json.dumps(output, indent=2) + '\n')
print(json.dumps(output, indent=2))
