import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('look_ledger', Path(__file__).resolve().parents[1] / 'research/model_continuous/look_ledger.py')
ledger = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ledger)

@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, 'LEDGER', tmp_path / 'ledger.jsonl')
    monkeypatch.setattr(ledger, 'OUTPUT', tmp_path / 'counts.md')
    return ledger


def test_counts_closure_and_idempotence(isolated):
    l = isolated
    for i in range(2):
        l.register_look('x', i, 'brier', .1, [-.1, .3], 10)
    assert l.look_count('x') == 2 and not l.is_closed('x')
    l.register_look('x', 2, 'brier', .1, [-.1, .3], 10)
    assert l.is_closed('x') and l.look_count('x') == 3
    l.register_look('x', 2, 'brier', .1, [-.1, .3], 10)
    assert l.look_count('x') == 3
    with pytest.raises(ValueError):
        l.register_look('x', 2, 'brier', .2, [-.1, .3], 10)
    l.register_look('other', 1, 'missing', None, None, 0)
    assert l.look_count('other') == 1 and not l.is_closed('other')


def test_holm_order_and_intervals(isolated):
    l = isolated
    for i, e in enumerate([3., 2., 1., .2]):
        l.register_look('x', i, 'score', e, [e-1.96, e+1.96], 20)
    rows = sorted(l.holm_adjust('x'), key=lambda x: x['p'])
    assert all(a['holm_p'] <= b['holm_p'] for a,b in zip(rows, rows[1:]))
    for r in rows:
        assert r['holm_p'] >= r['p']
        assert r['holm_ci'][0] <= r['ci'][0]
        assert r['holm_ci'][1] >= r['ci'][1]
        assert (r['holm_p'] <= .05) == (r['holm_ci'][1] < 0 or r['holm_ci'][0] > 0)
    l.register_look('x', 'missing', 'score', None, None, None)
    assert l.holm_adjust('x')[-1]['verdict'] == 'unavailable'


def test_reject_malformed(isolated):
    with pytest.raises(ValueError):
        isolated.register_look('x', 1, 'v', 1, [2, 3], 5)
