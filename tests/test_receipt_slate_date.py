"""Bugs BUG-012: dec08_hp receipts must not hard-code slate_date='2026-12-08'."""
import os, re, sys, importlib
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'research', 'live_snipe', 'dec08_hp')
sys.path.insert(0, D)
import slate_of

def test_ticker_date_and_majority(monkeypatch):
    monkeypatch.delenv('SLATE_DATE', raising=False)
    assert slate_of.ticker_date('KXNCAAMBTOTAL-26DEC09USCUSD-145') == '2026-12-09'
    assert slate_of.ticker_date('KXNBAPTS-26DEC08SASMEM-SASWEMBANYAMA1-25') == '2026-12-08'
    assert slate_of.ticker_date('garbage') is None
    assert slate_of.receipt_slate(['KXNBAPTS-26DEC09A-B-1', 'KXNHLGOAL-26DEC09C-D-1', 'KXNBAPTS-26DEC08E-F-1'], 'x') == '2026-12-09'
    assert slate_of.receipt_slate([], '2026-12-08') == '2026-12-08'

def test_env_override(monkeypatch):
    monkeypatch.setenv('SLATE_DATE', '2026-12-10')
    assert slate_of.receipt_slate(['KXNBAPTS-26DEC09A-B-1'], None) == '2026-12-10'

def test_no_hardcoded_receipt_slate():
    for f in ('build5.py', 'pp3.py', 'pp4.py'):
        s = open(os.path.join(D, f)).read()
        assert "slate_date='2026-12-08'" not in s, f
        assert 'receipt_slate(' in s, f
    s = open(os.path.join(D, 'pp4.py')).read()
    share = s[s.index('def share():'):s.index('POOL=json.load')]
    assert "'2026-12-08'" not in share and 'POOL_SLATE' in share
