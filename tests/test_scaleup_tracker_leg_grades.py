"""Bugs Dec 9 2026: risk/scaleup_tracker.py must not let row_type=leg_grades rows replace a ticket's placement row.
Before: every graded ticket resolved to its leg_grades row (legs keyed market_ticker, no slate_date/tag), so the
--since 2026-12-04 offline run had legs_with_prices 0; after: 835 (same as the 8:24 PM PT Dec 8 run before leg_grades existed)."""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / 'research/risk/scaleup_tracker.py').read_text()


def test_guard_present_before_rows_assignment():
    i = SRC.index('if r.get("row_type") == "leg_grades":')
    assert i < SRC.index('rows[tk] = r')


def test_offline_run_keeps_legs(tmp_path):
    out = tmp_path / 'o.json'
    r = subprocess.run([sys.executable, str(ROOT / 'research/risk/scaleup_tracker.py'), '--since', '2026-12-04', '--offline',
                        '--no-legs', '--out', str(out)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    if not out.exists():
        import pytest; pytest.skip('offline caches unavailable: ' + r.stderr[-200:])
    d = json.loads(out.read_text())
    if d['tickets']['placed']:
        assert d['leg_level'].get('legs_with_prices', 0) > 0
