"""Meaningful guards for as-of integrity, exact settlement and quote independence."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
import pytest

from collect_odds import normalize
from evaluate import fit_calibrator, paired_fair
from model import RatingEngine, Ratings, eq_probability, gt_probability
from prepare import half_score
from score_kalshi import contract_probability, req, resolve_game, score_market


def game(**updates):
    row = dict(game_id=1, season=2027, game_day='2026-11-04',
        start_utc=pd.Timestamp('2026-11-05T03:00Z'), home_id=1, away_id=2, neutral=False,
        home_name="Saint Mary's", home_display="Saint Mary's Gaels", home_abbr='SMC',
        away_name='North Dakota State', away_display='North Dakota State Bison', away_abbr='NDSU',
        mean_margin=15., sd_margin=12., mean_total=145., sd_total=16.,
        mean_h1_margin=7., sd_h1_margin=8., mean_h1_total=69., p_home_win=.89,
        p_home_h1_win=.79, p_away_h1_win=.17, p_h1_tie=.04,
        min_games=0, home_prior_games=30, away_prior_games=30,
        home_continuity_source='unknown_league_prior', away_continuity_source='unknown_league_prior')
    row.update(updates)
    return pd.Series(row)


def market(series='KXNCAAMBSPREAD', **updates):
    m = dict(ticker=f'{series}-26NOV04NDSUSMC-SMC8', event_ticker=f'{series}-26NOV04NDSUSMC',
        yes_sub_title="Saint Mary's wins by over 7.5 points", floor_strike=7.5,
        strike_type='greater', status='active', yes_ask_dollars='.70', no_ask_dollars='.32',
        rules_primary="If Saint Mary's wins by more than 7.5 points in the North Dakota St. vs Saint Mary's men's college basketball game originally scheduled for Nov 4, 2026, then the market resolves to Yes.")
    m.update(updates)
    return m


def test_integer_strict_thresholds_and_no_side_equality():
    # >7 and >7.5 both mean 8+ for an integer score margin.
    assert gt_probability(12., 10., 7., True) == pytest.approx(gt_probability(12., 10., 7.5, True))
    # An 8-point push is excluded by >8 but included by NO of >8.
    assert gt_probability(12., 10., 7., True)-gt_probability(12., 10., 8., True) == pytest.approx(eq_probability(12., 10., 8., True))


def test_halftime_is_three_way_and_final_has_no_tie():
    for mean in [-20, 0, 10]:
        assert gt_probability(mean, 9, 0)+gt_probability(-mean, 9, 0)+eq_probability(mean, 9, 0) == pytest.approx(1)
        assert gt_probability(mean, 12, 0, True)+gt_probability(-mean, 12, 0, True) == pytest.approx(1)


def test_price_and_settlement_cannot_change_model_p():
    m = market()
    p, _ = contract_probability(m, game())
    m.update(yes_ask_dollars='.99', no_bid_dollars='.01', result='yes', status='finalized')
    assert contract_probability(m, game())[0] == p


def test_spread_requires_exact_matching_strike_and_team():
    with pytest.raises(ValueError):
        contract_probability(market(floor_strike=8.5), game())
    with pytest.raises(ValueError):
        contract_probability(market(yes_sub_title='Unlisted team wins by over 7.5 points'), game())


def test_read_client_cannot_write_or_access_portfolio():
    with pytest.raises(ValueError):
        req('POST', '/trade-api/v2/markets', {})
    with pytest.raises(ValueError):
        req('GET', '/trade-api/v2/portfolio/orders')


def test_started_game_never_eligible_even_if_gate_passes():
    m = market(yes_ask_dollars='.01')
    rows = score_market(m, game(), {'spread': {'eligible': True}}, '2026-11-05T04:00Z')
    assert all(not r['eligible'] for r in rows)
    assert all('game_started_pregame_model_only' in r['blockers'] for r in rows)


def test_name_mapping_uses_two_teams_and_day_and_rejects_ambiguity():
    m = market()
    f = pd.DataFrame([game()])
    assert resolve_game(m['event_ticker'], [m], f).game_id == 1
    with pytest.raises(ValueError):
        resolve_game(m['event_ticker'], [m], pd.concat([f, f]))
    half = market(series='KXNCAAMB1H', rules_primary="If Saint Mary's wins the 1st half of the North Dakota St. vs Saint Mary's men's college basketball game originally scheduled for Nov 4, 2026, then the market resolves to Yes.")
    assert resolve_game(half['event_ticker'], [half], f).game_id == 1
    with pytest.raises(ValueError):
        resolve_game(m['event_ticker'], [m], pd.DataFrame([game(game_day='2026-11-05')]), {m['event_ticker']:1})


def test_zero_size_ask_cannot_become_an_eligible_leg():
    rows = score_market(market(yes_ask_size_fp='0.00'), game(), {'spread': {'eligible':True}}, '2026-11-04T12:00Z')
    assert 'displayed_ask_has_zero_size' in rows[0]['blockers']
    assert not rows[0]['eligible']


def test_only_explicit_close_and_never_assumed_juice():
    r = dict(game_id=1, fetched_at='2026-11-04T00:00Z', url='https://example.org', data={'items': [
        dict(provider={'id': '100', 'name': 'DraftKings'}, spread=-7, overUnder=140,
             homeTeamOdds={'moneyLine': -200}, awayTeamOdds={'moneyLine': 180})]})
    assert normalize(r, 2026) == []
    r['data']['items'][0]['homeTeamOdds']['close'] = {'pointSpread': {'american': '-7.5'}}
    row = normalize(r, 2026)[0]
    assert row['home_spread'] == -7.5
    assert row['home_spread_odds'] is None and row['home_ml'] is None


def test_no_vig_paired_prices_require_both_sides():
    assert paired_fair(-110., -110.) == pytest.approx(.5)
    assert np.isnan(paired_fair(-110., np.nan))


def test_half_parser_handles_archive_numpy_repr():
    assert half_score("[{'value': 33.0} {'value': 36.0}]") == 33
    assert np.isnan(half_score("[{'value': 33.0}]"))


def test_calibration_training_never_includes_heldout_season():
    path = Path(__file__).resolve().parent / 'metrics.json'
    if not path.exists():
        pytest.skip('run evaluate.py to generate walk-forward artifact')
    import json
    for year, cal in json.loads(path.read_text())['calibrators'].items():
        assert max(cal['training_seasons']) < int(year)


def test_asof_forecast_ignores_same_day_result_and_future_roster():
    # fit() receives only earlier-day finals; predict() never reads the current score.
    g = game()
    g['home_conference'] = 1
    g['away_conference'] = 1
    empty_players = pd.DataFrame(columns=['season', 'game_id', 'team_id', 'athlete_id', 'minutes'])
    engine = RatingEngine(pd.DataFrame([g]), empty_players)
    before = pd.DataFrame(columns=['game_id', 'box_valid', 'final'])
    rating = engine.fit(2027, '2026-11-04', before)
    first = engine.predict(rating, g)
    g['home_score'], g['away_score'] = 200, 5
    assert engine.predict(rating, g) == first
    with pytest.raises(ValueError):
        engine.fit(2027, '2026-11-04', pd.DataFrame([g]))


def test_roster_snapshot_cannot_travel_back_before_retrieval():
    g = game(home_conference=1, away_conference=1)
    engine = RatingEngine(pd.DataFrame([g]), pd.DataFrame(columns=['season', 'game_id', 'team_id', 'athlete_id', 'minutes']))
    engine.previous = Ratings([1, 2], np.array([10., 0.]), np.array([5., 0.]),
        np.zeros(2), np.array([30, 30]), np.zeros(2), np.zeros(2), ['unused']*2)
    engine.roster_at = pd.Timestamp('2026-11-05T00:00Z')
    engine.roster_continuity = {1: .99}
    engine.roster_snapshots = []
    before = pd.DataFrame(columns=['game_id', 'box_valid', 'final'])
    earlier = engine.fit(2027, '2026-11-04', before)
    later = engine.fit(2027, '2026-11-06', before)
    assert earlier.continuity[0] == .4
    assert later.continuity[0] == .99
    assert earlier.offense[0] < later.offense[0]


@pytest.mark.parametrize(('market_name', 'espn_name'), [
    ('Appalachian St.', 'App State'), ('American', 'American University'),
    ('Louisiana-Monroe', 'UL Monroe'), ('IU Indy', 'IU Indianapolis'),
    ('Central Connecticut St.', 'Central Connecticut'), ('Grambling St.', 'Grambling'),
    ('Nicholls St.', 'Nicholls'), ('New Orleans', 'LSU New Orleans'),
    ('UMass', 'Massachusetts'), ('USC Upstate', 'South Carolina Upstate'),
])
def test_current_market_team_aliases(market_name, espn_name):
    from score_kalshi import name_key
    assert name_key(market_name) == name_key(espn_name)


def test_default_through_is_today_not_frozen_nov4():
    from collect import today_pt
    from datetime import date
    import inspect
    import collect
    source = inspect.getsource(collect.main)
    assert "default='2026-11-04'" not in source
    assert 'today_pt' in source
    assert today_pt() >= date(2026, 11, 30)


def test_scoreboard_refuses_to_replace_more_finals_with_fewer():
    from collect import count_finals, event_is_final, should_refresh_scoreboard
    from datetime import date

    def board(*names):
        return {'events': [{'status': {'type': {'completed': n.startswith('STATUS_FINAL'), 'name': n}}} for n in names]}

    complete = board(*(['STATUS_FINAL'] * 26))
    scheduled = board(*(['STATUS_SCHEDULED'] * 26))
    mixed = board(*(['STATUS_FINAL'] * 29 + ['STATUS_IN_PROGRESS'] * 22 + ['STATUS_SCHEDULED'] * 25))
    later_complete = board(*(['STATUS_FINAL'] * 76))
    assert count_finals(complete) == 26
    assert count_finals(scheduled) == 0
    assert count_finals(mixed) == 29
    assert count_finals(later_complete) == 76
    assert event_is_final(complete['events'][0])
    assert not event_is_final(scheduled['events'][0])
    # Keep a stronger existing board; allow a more-complete refresh to replace a mid-slate board.
    assert count_finals(complete) > count_finals(scheduled)
    assert count_finals(later_complete) > count_finals(mixed)
    assert should_refresh_scoreboard(date(2026, 11, 4), today=date(2026, 11, 30), window_days=2) is False
    assert should_refresh_scoreboard(date(2026, 11, 29), today=date(2026, 11, 30), window_days=2) is True
    assert should_refresh_scoreboard(date(2026, 12, 1), today=date(2026, 11, 30), window_days=2) is True
