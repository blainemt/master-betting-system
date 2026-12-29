"""Behavioral checks for priors, information timing and paper combo constraints."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import math

import pytest
from scipy.stats import poisson

from models.nba_hierarchical import State, probability

PATH = Path(__file__).resolve().parents[1]/'research/codex_fix_newplayers_2026-11-02/build_normal_combo.py'
SPEC = importlib.util.spec_from_file_location('normal_combo_test_module', PATH)
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)


def row(pid, date, points=20., attempts=8., made=3., minutes=30., starter=True, pos='G'):
    return dict(pid=pid, name=pid, gid=pid+date, date=date, team='T', minutes=minutes,
                points=points, rebounds=5., assists=5., pra=points+10.,
                three_attempts=attempts, threes=made, usage=20., starter=starter, position=pos)


def populated():
    s = State()
    for n in range(20):
        for pid in ['player', 'peer1', 'peer2', 'peer3']:
            s.update([row(pid, f'2025-11-{n+1:02}')])
    return s


def test_veteran_borrows_own_previous_season_and_weights_games():
    s = populated()
    for n in range(6):
        s.update([row('player', f'2026-10-{n+20:02}', points=30.)])
    p = s.project('player', '2026-11-02')
    assert (p['current_n'], p['prior_n'], p['prior_equivalent_games']) == (6, 20, 20)
    assert p['prior_source'] == 'last_season_player_and_role'
    expected = (6*1. + 20*p['anchor_rates']['points'])/26
    assert p['means']['points'] == pytest.approx(30*expected)


def test_new_player_uses_shooting_role_and_does_not_get_league_prior():
    s = populated()
    for n in range(3):
        s.update([row('rookie', f'2026-10-{n+20:02}')])
    p = s.project('rookie', '2026-11-02')
    assert p['group'] == 'new_no_prior_nba'
    assert p['prior_source'] == 'position_usage_3pa_peers'
    assert p['prior_n'] == 0 and p['peer_n'] == 4
    assert p['means']['three_attempts'] == pytest.approx(8.)
    # No historical center peers: fail closed rather than substitute league rate.
    assert s.project('rookie', '2026-11-02', {'asof': '2026-10-01', 'position': 'C'}) is None


def test_minutes_use_recent_starts_and_ignore_target_outcome():
    s = populated()
    for n, mins in enumerate([35., 34., 36., 10., 35.]):
        s.update([row('player', f'2026-10-{n+20:02}', minutes=mins, starter=mins > 10)])
    p = s.project('player', '2026-11-02')
    assert p['minutes_source'] == 'recent_starts'
    assert p['minutes'] == 35.
    s.update([row('player', '2026-11-02', points=80., attempts=25., made=20., minutes=48.)])
    assert s.project('player', '2026-11-02') == p


def test_attempt_volume_and_accuracy_are_separate():
    a, b = populated(), populated()
    for n in range(3):
        day = f'2026-10-{n+20:02}'
        a.update([row('player', day, attempts=8., made=1.)])
        b.update([row('player', day, attempts=8., made=5.)])
    x, y = a.project('player', '2026-11-02'), b.project('player', '2026-11-02')
    assert x['means']['three_attempts'] == y['means']['three_attempts']
    assert x['three_pct'] < y['three_pct']
    for p in [x, y]:
        assert p['means']['threes'] == pytest.approx(p['means']['three_attempts']*p['three_pct'])


def test_strict_integer_sides_and_calibration_complement():
    p = dict(means={'points': 3.}, event_date='2026-11-02')
    artifact = dict(alpha={'points': 0.}, calibration={'points': [.1, .8]})
    under = probability(p, 'player_points', 3., 'under', artifact, False)
    over = probability(p, 'player_points', 3., 'over', artifact, False)
    assert under == pytest.approx(poisson.cdf(2, 3))
    assert under+over == pytest.approx(1-poisson.pmf(3, 3))
    assert sum(probability(p, 'player_points', 2.5, side, artifact) for side in ['over', 'under']) == pytest.approx(1.)
    artifact['training_cutoff'] = '2026-11-02'
    with pytest.raises(ValueError, match='strictly before'):
        probability(p, 'player_points', 2.5, 'over', artifact)


def test_draft_profile_requires_prior_timestamp():
    s = populated()
    with pytest.raises(ValueError, match='strictly earlier'):
        s.project('new_player', '2026-11-02', {'asof': '2026-11-02', 'position': 'G'})
    assert s.project('new_player', '2026-11-02') is None


def combo_rows(n=12):
    now = datetime(2026, 11, 2, 20, tzinfo=timezone.utc)
    return now, [dict(player=f'Player {i}', event_id=f'event{i//2}', market='player_points', line=19.5,
        selection='over', ticker=f'KXTEST-{i}', model_p=.65, ask=.5, model_policy='test-v1',
        calibration_status='validated', is_main=True, main_line_source='captured_main',
        captured_at=(now-timedelta(minutes=1)).isoformat(), start_utc=(now+timedelta(hours=1)).isoformat(),
        state='pre', board_verified=True) for i in range(n)]


def test_combo_hits_payout_range_without_duplicate_players_or_excess_game_exposure():
    now, rows = combo_rows()
    rows += [dict(rows[0], ticker='ANOTHER-STAT', market='player_assists')]
    result = BUILDER.build(rows, now)
    c = result['combo']
    assert result['status'] == 'paper_combo'
    assert 8 <= c['n_legs'] <= 15
    assert 500 <= c['indicative_gross_multiplier'] <= 1000
    assert len({r['player_key'] for r in c['legs']}) == c['n_legs']
    assert all(sum(x['event_id'] == r['event_id'] for x in c['legs']) <= 2 for r in c['legs'])
    assert c['executable'] is False


@pytest.mark.parametrize('change', [dict(is_main=False), dict(model_p=.49), dict(state='in'),
                                   dict(calibration_status='unvalidated'), dict(ask=50),
                                   dict(captured_at='2026-11-02T19:00:00+00:00')])
def test_builder_rejects_unverified_or_negative_edge_inputs(change):
    now, rows = combo_rows()
    result = BUILDER.build([dict(r, **change) for r in rows], now)
    assert result['status'] == 'no_feasible_combo'
    assert result['eligible_candidates'] == 0


def test_builder_returns_infeasible_instead_of_padding():
    now, rows = combo_rows(7)
    assert BUILDER.build(rows, now)['combo'] is None


def test_builder_selection_is_invariant_to_outcome_fields():
    now, rows = combo_rows()
    a = BUILDER.build(rows, now)['combo']
    b = BUILDER.build([dict(r, actual=100, y=1, result='win') for r in rows], now)['combo']
    assert [r['ticker'] for r in a['legs']] == [r['ticker'] for r in b['legs']]
