"""Offline UI coverage: ESPN fixture and injected candidates, no network."""
import copy
import json
from pathlib import Path
import pytest
from research.live_snipe.live_state import parse_summary
from ui_games import render_live_game, rebuild_candidate, failure_chips
from engine import parlay_rules

NOW = 1800000000.

@pytest.fixture
def state():
    return parse_summary(json.loads((Path(__file__).parent / 'fixtures/live_nba.json').read_text()), NOW)

@pytest.fixture
def row():
    return dict(ticker='PROP-X', game='BOS@NYK', player='Test Player', stat='pts', strike=25,
                ask=.88, bid=.86, est=.01, quote_ts=NOW)


def test_live_render_and_recompute(state, row):
    leg, reasons = rebuild_candidate(row, state, NOW)
    assert leg['live_p'] > .89 and not reasons
    html = render_live_game(state, [row], NOW)
    for text in ('NYK 100', 'Q4', '5:00', '30.5', 'Starter', 'Floor unknown',
                 'Kalshi ask 88.0¢', 'gap', 'Passes leg rules', 'Passes ticket rules'):
        assert text in html
    state['players']['Test Player']['fouls'] = 4
    state['blowout_high'] = True
    html = render_live_game(state, [row], NOW)
    assert 'Fouls ≥4' in html and 'Blowout' in html


def test_stale_and_future_evidence_fail_closed(state, row):
    for ts in (NOW-61, NOW+1, None):
        leg, reasons = rebuild_candidate(dict(row, quote_ts=ts), state, NOW)
        assert leg['live_p'] is None
        assert 'Cached quote stale or unavailable' in reasons
    state['fetched_at'] = NOW-61
    assert rebuild_candidate(row, state, NOW)[0]['live_p'] is None


def test_unknown_lineup_and_escaped_notes(state, row):
    state['players']['Test Player']['starter'] = None
    state['injuries'] = {'<script>': '<img onerror=x>'}
    html = render_live_game(state, [row], NOW)
    assert 'Starter / lineup' in html and 'Model unavailable' in html
    assert '<script>' not in html and '&lt;script&gt;' in html


def test_all_rule_chips():
    leg = dict(live=True, p_model=.88, ask=.95, mid=.8, player='X', starter=False,
               in_lineup=False, fouls=4, margin=25, period=4, league='nba', game='g')
    reasons = parlay_rules.admit(leg)[1]
    reasons += parlay_rules.admit(dict(leg, p_model=.99, ask=.5))[1]
    reasons += parlay_rules.ticket_reasons([leg]*3)
    reasons += ['Joint probability below 0.10 floor', 'EV below zero floor']
    chips = failure_chips(reasons)
    for label in ('Model ≥89%', 'Ask ≤90¢', 'Gap ≤15pt', 'Starter / lineup',
                  'Fouls ≥4', 'Blowout', '≤1/player', '≤2/game', 'Joint ≥10%', 'EV ≥0'):
        assert label in chips
    assert 'title=' in chips


def test_ticket_context_detects_duplicate(state, row):
    html = render_live_game(state, [row, row, row], NOW)
    assert '≤1/player' in html and '≤2/game' in html
    assert 'Hypothetical candidate set' in html


def test_empty_and_missing_stats(state, row):
    assert 'No cached live candidates' in render_live_game(state, [], NOW)
    state['players'] = {}
    assert rebuild_candidate(row, state, NOW)[0]['live_p'] is None


def test_game_line_uses_current_state(state):
    row = dict(ticker='KXNBAGAME-26OCT28BOSNYK-NYK', game='BOS@NYK', kind='game_line',
               stat='KXNBAGAME', who='NYK', strike=0, ask=.88, bid=.86, est=.01,
               quote_ts=NOW, pre_spread_home=0, pre_total=228)
    leg, _ = rebuild_candidate(row, state, NOW)
    assert leg['kind'] == 'ml' and leg['player'] is None
    assert leg['live_p'] is not None
    assert 'NYK' in render_live_game(state, [row], NOW)


def test_deep_context_explicit_empties(state):
    html = render_live_game(state, [], NOW)
    assert 'Play-by-play unavailable' in html
    assert 'Team fouls (box score totals, not quarter bonus)' in html
    assert 'NYK: unavailable' in html
    assert 'no on-floor players reported' in html
    state['players'] = {}
    assert 'Player minutes / fouls unavailable' in render_live_game(state, [], NOW)
    state['pbp_available'] = True
    assert 'No scoring, foul, or substitution events' in render_live_game(state, [], NOW)


def test_context_escapes_source_text_and_labels_partial_unit(state):
    state['players']['Test Player'].update(team='NYK', on_floor=True)
    state['team_fouls'] = {'NYK': 17}
    state['recent_events'] = [dict(text='<script>foul</script>', category='foul',
                                   period=5, clock='1:02')]
    html = render_live_game(state, [], NOW)
    assert 'NYK: Test Player (partial feed; full unit unavailable)' in html
    assert 'NYK: 17' in html and 'OT1 1:02' in html
    assert '<script>' not in html and '&lt;script&gt;' in html


def test_paper_joint_visible_with_rule_failures(state, row):
    html = render_live_game(state, [row, row], NOW)
    assert 'Paper combo preview' in html
    assert 'Joint Model ' in html and 'independent-product heuristic' in html
    assert '≤1/player' in html
    html = render_live_game(state, [dict(row, quote_ts=NOW - 61)], NOW)
    assert 'Joint Model unavailable' in html
