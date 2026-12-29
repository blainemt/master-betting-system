import importlib
from research.live_snipe import quote_accept as qa

def q(y): return {'status': 'open', 'no_bid_dollars': str(1 - y), 'id': str(y)}

def test_c5_case_refused():
    # C5: posted ask product 0.14764 (6.8x); first quote yes 0.292 (3.4x) must be refused
    assert not qa.acceptable(0.292, 0.14764455576930158)
    best, why = qa.choose([q(0.292)], 0.14764455576930158, elapsed_s=120)
    assert best is None and 'refuse' in why

def test_accepts_at_80pct():
    pa = 0.1476
    assert qa.acceptable(pa / 0.80, pa)
    assert qa.acceptable(pa, pa)
    assert not qa.acceptable(pa / 0.79, pa)

def test_waits_and_takes_best():
    pa = 0.10
    assert qa.choose([q(0.11)], pa, elapsed_s=5)[0] is None           # too early
    assert qa.choose([q(0.11)], pa, elapsed_s=40)[0] is None          # only 1 quote, keep collecting
    best, _ = qa.choose([q(0.124), q(0.11)], pa, elapsed_s=40)
    assert best['id'] == '0.11'
    best, _ = qa.choose([q(0.11)], pa, elapsed_s=80)                   # window over, single good quote ok
    assert best is not None

def test_env_cannot_loosen(monkeypatch):
    monkeypatch.setenv('KALSHI_MIN_PAYOUT_RATIO', '0.3')
    m = importlib.reload(qa)
    assert m.MIN_PAYOUT_RATIO == 0.80
    monkeypatch.delenv('KALSHI_MIN_PAYOUT_RATIO')
    importlib.reload(qa)

def test_extra_rule_also_required():
    pa = 0.10
    best, why = qa.choose([q(0.11), q(0.12)], pa, elapsed_s=40, extra_ok=lambda y, p: y <= 0.05)
    assert best is None
