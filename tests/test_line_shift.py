import math

import pytest
from scipy.stats import nbinom, poisson

from engine import line_shift as ls
from feeds import dabble_board as dbd


@pytest.mark.parametrize('size', [None, 8., 12.])
@pytest.mark.parametrize('line', [.5, 1., 4.5, 12.])
def test_inversion_recovers_anchor_including_pushes(size, line):
    p = ls.probabilities(line, 4.2, size)['over_no_push']
    assert ls.implied_mean(line, p, size) == pytest.approx(4.2, abs=1e-7)


def test_integer_push_is_neither_win_nor_loss():
    p = ls.probabilities(2., 2.)
    assert p['over'] + p['under'] + p['push'] == pytest.approx(1)
    assert p['push'] == pytest.approx(poisson.pmf(2, 2))
    assert p['under'] == pytest.approx(poisson.cdf(1, 2))
    assert p['under_no_push'] == pytest.approx(p['under'] / (1-p['push']))


def test_rantanen_less_half_point_differs_from_less_one_and_half():
    anchor = ls.probabilities(1.5, 1.1)['under_no_push']
    p = ls.reprice(1.5, .5, over_prob=1-anchor)
    assert p['under_no_push'] == pytest.approx(math.exp(-1.1))
    assert p['under_no_push'] < anchor
    assert p['push'] == 0


def test_saved_mean_and_dispersion_preferred():
    row = dict(league='nba', market='PROP:player_points', selection='under', line=20.5,
               dabble_line=15.5, projected_stat=22., dispersion=5., model_prob=.7, fair_prob=.55)
    r = ls.annotate(row)
    assert r['dabble_line_prob_model'] == pytest.approx(nbinom.cdf(15, 5, 5/27))
    assert r['model_prob'] == row['model_prob']
    assert r['line'] == 20.5
    assert 'dabble_line_prob_model' not in row
    assert r['dabble_line_prob_book'] != r['fair_prob']


def test_no_model_estimate_fabricated_without_mean():
    r = ls.annotate(dict(league='nhl', market='PROP:player_points', selection='under',
                         line=1.5, dabble_line=.5, model_prob=.8, fair_prob=.6))
    assert r['dabble_line_prob_model'] is None
    assert 0 < r['dabble_line_prob_book'] < .6
    assert 'mean unavailable' in r['dabble_line_note']


def test_continuous_saved_mean_and_inversion():
    p = ls.reprice(100., 110., over_prob=.5, sd=10., continuous=True)
    assert p['mean'] == pytest.approx(100.)
    assert p['over'] == pytest.approx(.1586552539)
    assert p['push'] == 0
    assert p['under'] + p['over'] == pytest.approx(1)


@pytest.mark.parametrize('kwargs', [dict(mean=-1), dict(mean=1,size=0), dict(mean=1,continuous=True), dict(mean=float('nan'))])
def test_bad_distribution_rejected(kwargs):
    with pytest.raises(ValueError): ls.probabilities(1.5, **kwargs)


def test_unsupported_stat_and_missing_book_stay_unavailable():
    r = ls.annotate(dict(league='nfl', market='PROP:player_pass_yds', line=200.5,
                         dabble_line=210.5, selection='under'))
    assert r['dabble_line_prob_book'] is None
    assert 'unavailable' in r['dabble_line_note']


def test_flag_cannot_bypass_failed_live_validation(monkeypatch):
    assert not ls.enabled('2026-10-29', {'DABBLE_LINE_SHIFT':'1'})
    assert not ls.enabled('2026-10-30', {})
    monkeypatch.setattr(ls, 'LIVE_VALIDATED', True)
    assert not ls.enabled('2026-10-29', {})
    assert ls.enabled('2026-10-30', {})
    assert not ls.enabled('2026-10-30', {'DABBLE_LINE_SHIFT':'0'})


def board_row(line, start='2026-10-30T23:00:00Z'):
    return dict(league='nhl', key=dbd.norm('Example Player'), stat='points', line=line,
                under=True, over=True, start_utc=start)


def candidate():
    return dict(league='nhl', player='Example Player', market='PROP:player_points', line=1.5,
                selection='under', projected_stat=1.1, fair_prob=.6, start_utc='2026-10-30T23:00:00+00:00')


def test_live_board_annotates_unique_side_and_event_only():
    board = dict(rows=[board_row(.5)])
    r = dbd.annotate_line_shift(candidate(), board)
    assert r['dabble_line'] == .5
    assert r['dabble_line_prob_model'] == pytest.approx(math.exp(-1.1))
    wrong_game = dict(rows=[board_row(.5, '2026-10-31T23:00:00Z')])
    assert 'dabble_line' not in dbd.annotate_line_shift(candidate(), wrong_game)
    unavailable = board_row(.5); unavailable['under'] = False
    assert 'dabble_line' not in dbd.annotate_line_shift(candidate(), dict(rows=[unavailable]))


def test_ambiguous_board_never_cherry_picks():
    r = dbd.annotate_line_shift(candidate(), dict(rows=[board_row(.5),board_row(2.5)]))
    assert 'dabble_line_prob_model' not in r
    assert 'Multiple' in r['dabble_line_note']


def test_matching_strike_is_unchanged():
    r = candidate()
    assert dbd.annotate_line_shift(r, dict(rows=[board_row(1.5)])) == r


def test_best20_dropped_mismatch_contains_paper_repricing():
    from scripts.best20 import board_filter
    row = dict(candidate(), venue='Dabble', _notes=[])
    board = dict(rows=[board_row(.5)], leagues=['nhl'], errors={})
    keep, dropped = board_filter([row], board)
    assert keep == []
    assert dropped[0]['status'] == 'line_diff'
    assert dropped[0]['dabble_line_prob_model'] == pytest.approx(math.exp(-1.1))
    assert row['line'] == 1.5


def test_saved_poisson_variance_does_not_use_market_nb_prior():
    r = ls.annotate(dict(league='nba', market='PROP:player_points', selection='over',
                         line=4.5, dabble_line=2.5, projected_stat=4., predictive_sd=2.))
    assert r['dabble_line_prob_model'] == pytest.approx(poisson.sf(2, 4))


def test_vector_research_inversion_agrees_with_runtime():
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / 'research/loop_runs/build_2026-10-29/b4_validate.py'
    spec = importlib.util.spec_from_file_location('b4_validate', path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    for size in (None, 8.):
        pred = mod.shifted([1., 4.5], [.4, .55], [.5, 2.], size)
        expected = [ls.reprice(a,b,p,size=size)['over_no_push']
                    for a,p,b in [(1.,.4,.5),(4.5,.55,2.)]]
        assert pred == pytest.approx(expected, abs=1e-9)
