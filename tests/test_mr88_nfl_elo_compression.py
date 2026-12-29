"""MR-88 regression: NFL alt spread/total probabilities must respond to the strike."""
import pytest

import game_model
from models.v2.games import runtime


SEA_LAR = dict(home_abbr='SEA', away_abbr='LAR')
DATE = '2026-12-25'


def test_frozen_elo_link_is_compressed_but_adapter_is_not():
    # Documents the root cause: the frozen Elo spread link barely moves across 19 points.
    frozen_lo = runtime.probability('nfl', DATE, SEA_LAR, 'SPREAD', 'home', -1.5)['prob']
    frozen_hi = runtime.probability('nfl', DATE, SEA_LAR, 'SPREAD', 'home', -20.5)['prob']
    assert runtime.probability('nfl', DATE, SEA_LAR, 'SPREAD', 'home', -1.5)['version'].endswith(':elo')
    assert abs(frozen_lo - frozen_hi) < 0.12


def test_nfl_alt_spreads_follow_the_strike(monkeypatch):
    monkeypatch.setattr(game_model, 'simulator', lambda: None)
    home_easy = game_model.probability('nfl', DATE, SEA_LAR, 'SPREAD', 'home', -1.5)
    home_hard = game_model.probability('nfl', DATE, SEA_LAR, 'SPREAD', 'home', -20.5)
    away_long = game_model.probability('nfl', DATE, SEA_LAR, 'SPREAD', 'away', -14.5)
    assert 'elo-glm-ml' in home_easy['version']
    assert home_easy['prob'] - home_hard['prob'] > 0.30
    assert away_long['prob'] < 0.15  # LAR -14.5 as road underdog-ish longshot; ask was 0.05, frozen Elo said 0.43
    # Complementary half-point sides still sum to 1.
    comp = game_model.probability('nfl', DATE, SEA_LAR, 'SPREAD', 'away', 3.5)['prob']
    home = game_model.probability('nfl', DATE, SEA_LAR, 'SPREAD', 'home', -3.5)['prob']
    assert home + comp == pytest.approx(1, abs=1e-9)


def test_nfl_alt_totals_follow_the_strike(monkeypatch):
    monkeypatch.setattr(game_model, 'simulator', lambda: None)
    low = game_model.probability('nfl', DATE, SEA_LAR, 'TOTAL', 'over', 19.5)
    high = game_model.probability('nfl', DATE, SEA_LAR, 'TOTAL', 'over', 62.5)
    under = game_model.probability('nfl', DATE, SEA_LAR, 'TOTAL', 'under', 40.5)
    mid = game_model.probability('nfl', DATE, SEA_LAR, 'TOTAL', 'over', 40.5)
    assert low['version'].startswith('prior-scoring-total+')
    assert low['prob'] > 0.85 and high['prob'] < 0.20
    assert low['prob'] - high['prob'] > 0.5
    assert mid['prob'] + under['prob'] == pytest.approx(1, abs=1e-9)


def test_nfl_moneyline_still_uses_frozen_estimator(monkeypatch):
    monkeypatch.setattr(game_model, 'simulator', lambda: None)
    ml = game_model.probability('nfl', DATE, SEA_LAR, 'ML', 'home', None)
    assert ml['version'] == 'v2-games-frozen:nfl:h2h:glm'
    assert ml['prob'] == pytest.approx(runtime.probability('nfl', DATE, SEA_LAR, 'ML', 'home', None)['prob'])


def test_non_elo_frozen_spread_is_kept(monkeypatch):
    monkeypatch.setattr(game_model, 'simulator', lambda: None)
    monkeypatch.setattr(runtime, 'probability', lambda *a: dict(prob=0.61, version='v2-games-frozen:nfl:spreads:glm'))
    out = game_model.probability('nfl', DATE, SEA_LAR, 'SPREAD', 'home', -3.5)
    assert out['prob'] == 0.61
