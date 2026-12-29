import math
from datetime import datetime, timedelta, timezone
from edge_lab import pm1


def test_fee_rounding():
    assert pm1.kfee(.5) == .02  # 0.07*.25 = 1.75c -> 2c
    assert pm1.kfee(.95) == .01
    assert pm1.kfee(.30) == .02  # 1.47c -> 2c


def test_label_match():
    assert pm1.label_match('Los Angeles L', 'Los Angeles Lakers')
    assert not pm1.label_match('Los Angeles L', 'Los Angeles Clippers')
    assert pm1.label_match('Montreal', 'Montréal Canadiens')
    assert pm1.title_labels('Baltimore at Green Bay Winner?') == ['Baltimore', 'Green Bay']
    assert pm1.title_labels('Game 1: Cleveland vs Miami Winner?') is None


def test_quote_window_and_buy():
    start = datetime(2026, 1, 10, 0, 0, tzinfo=timezone.utc)
    dec = start - timedelta(minutes=60)
    t = int(dec.timestamp())
    c = [(t - 300, .40, .42), (t - 60, .44, .46), (t + 60, .9, .95)]
    assert pm1.quote(c, dec) == (.44, .46)
    assert pm1.quote([(t - 300, .4, .42)], dec) is None
    g = dict(canon_is_yes=False, yes_won=False)
    b = pm1.buy(g, (.44, .46), True)  # canonical is the NO side of stored market
    assert math.isclose(b['price'], .56) and b['won'] and math.isclose(b['net'], 1 - .56 - pm1.kfee(.56))


def test_bh_and_score_null():
    q = pm1.bh([.001, .5, 1, 1])
    assert q[0] == .004 and q[2] == 1
    games = {}
    rows = []
    for i in range(60):
        k = f'g{i}'
        games[k] = dict(sport='NBA', start=datetime(2026, 1 + i % 2, 5, tzinfo=timezone.utc))
        won = i % 2 == 0
        rows.append((k, dict(net=(1 if won else 0) - .5, cost=.5, won=won, price=.5)))
    pm1.DRAWS = 999
    W, idx, st = pm1.bootstrap_weights(games, list(games))
    r = pm1.score(rows, games, W, idx, st)
    assert r['status'] == 'scored' and abs(r['roi']) < 1e-9 and r['p'] > .2


import unittest


class PM1Test(unittest.TestCase):
    def test_all(self):
        for f in (test_fee_rounding, test_label_match, test_quote_window_and_buy, test_bh_and_score_null):
            f()
