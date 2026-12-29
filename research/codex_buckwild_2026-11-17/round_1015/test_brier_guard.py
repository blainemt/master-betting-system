"""Fictional fixtures only. Never invoke a real source or an outcome lookup."""
from pathlib import Path
import io
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts import real_kalshi_leg_loader as loader
from scripts import daily_model_reliability_20261115 as monitor

A = 'KXNBAPTS-26NOV15NYKBOSPLAYERA-20'
B = 'KXNBAPTS-26NOV15NYKBOSPLAYERB-20'
C = 'KXNBAPTS-26NOV15LALGSWPLAYERC-20'


def row(ticker, y, game):
    return {'ticker': ticker, 'hit': y, 'game': game, 'ticket': 'fiction',
            'p': .8, 'price_used': .5, 'day': '2026-11-15'}


@pytest.mark.parametrize('games,tickers', [
    ((loader.game_of(A), loader.game_of(B)), (A, B)),
    (('game1', 'game1'), (A, B)),
    (('game1', 'game2'), (A, C)),
    ((None, None), (A, B)),
])
def test_brier_point_estimates_without_unverified_inference(games, tickers):
    rows = [row(tickers[0], 1, games[0]), row(tickers[1], 0, games[1])]
    stats = loader.brier_model_vs_price(rows, seed=1015, draws=50)
    assert stats['n'] == 2 and stats['tickets'] == 1
    assert stats['games'] is None and stats['ci'] is None
    assert stats['brier_model'] == pytest.approx(((.8 - 1)**2 + (.8 - 0)**2) / 2)
    assert stats['brier_price'] == pytest.approx(.25)
    assert stats['diff'] == pytest.approx(.09)
    assert stats['mean_p'] == pytest.approx(.8)
    assert stats['mean_price'] == pytest.approx(.5)
    assert stats['hit'] == pytest.approx(.5)
    assert 'physical games unknown' in loader.format_brier_report(stats, 'fixture')
    assert 'CI unavailable' in loader.format_brier_report(stats, 'fixture')
    out = loader.report_brier_windows(rows, stream=io.StringIO())
    assert out['all']['games'] is None and out['nov']['ci'] is None


def test_empty_and_monitor_source_guard():
    stats = loader.brier_model_vs_price([])
    assert stats['n'] == 0 and stats['games'] == 0 and stats['ci'] is None
    assert 'n=0' in loader.format_brier_report(stats, 'empty')
    with pytest.raises(RuntimeError, match='disabled'):
        monitor.require_seal_safe_sources()
    with pytest.raises(RuntimeError, match='disabled'):
        monitor.load(None)
