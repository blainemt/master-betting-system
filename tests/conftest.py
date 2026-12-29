"""Keep synthetic grading/iteration tests independent of the running real ledger."""
import pytest


@pytest.fixture(autouse=True)
def isolated_grading_ledger(request, monkeypatch, tmp_path):
    if request.node.path.name not in {
        'test_edge_learning.py', 'test_grading_fixes.py', 'test_pick_tracking.py',
        'test_real_entries.py', 'test_real_voids.py',
    }:
        return
    from models import real_entries, real_kalshi
    monkeypatch.setenv('MB_DATA_DIR', str(tmp_path))
    monkeypatch.setenv('MB_SNAPSHOT_DB', str(tmp_path / 'snapshots.db'))
    # Explicit paths in loader tests still exercise the real import implementation.
    for module in (real_entries, real_kalshi):
        original = module.load
        monkeypatch.setattr(module, 'load',
                            lambda a, path=tmp_path / 'empty.jsonl', loader=original: loader(a, path))
