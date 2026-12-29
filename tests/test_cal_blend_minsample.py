"""Minimum-sample exception for the calibrated-blend every-night gate."""
from scripts.fit_cal_blend import MIN_NIGHT_N, evaluate_live, night_gate_status


def _night(holdout, n, better=True):
    raw, cal = (0.20, 0.18) if better else (0.18, 0.20)
    return dict(holdout=holdout, n=n, events=max(1, n // 2),
                brier_raw=raw, brier_cal=cal, ll_raw=raw + 0.4, ll_cal=cal + 0.4,
                brier_market=0.19, ll_market=0.59)


def test_min_night_n_is_thirty():
    assert MIN_NIGHT_N == 30


def test_small_night_is_insufficient_sample():
    assert night_gate_status(_night('2026-11-08', 8, better=False)) == 'insufficient sample'
    assert night_gate_status(_night('2026-11-08', 29, better=True)) == 'insufficient sample'


def test_complete_night_pass_and_fail():
    assert night_gate_status(_night('2026-11-09', 30, better=True)) == 'pass'
    assert night_gate_status(_night('2026-11-09', 349, better=False)) == 'fail'


def test_gate_ignores_tiny_night_and_passes():
    wf = [_night('2026-11-07', 349, True), _night('2026-11-08', 8, False), _night('2026-11-09', 1213, True)]
    ok, nights = evaluate_live(wf)
    assert ok is True
    assert [w['gate'] for w in nights] == ['pass', 'insufficient sample', 'pass']


def test_gate_still_fails_when_an_evaluable_night_fails():
    wf = [_night('2026-11-07', 349, True), _night('2026-11-09', 200, False)]
    ok, nights = evaluate_live(wf)
    assert ok is False
    assert nights[1]['gate'] == 'fail'


def test_all_insufficient_does_not_go_live():
    ok, nights = evaluate_live([_night('2026-11-08', 8, True)])
    assert ok is False
    assert nights[0]['gate'] == 'insufficient sample'
