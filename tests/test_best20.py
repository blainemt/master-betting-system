import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import best20 as b


def test_tag_is_graded_by_official_lists():
    # daily_top50.official(c, '*') grades every 'list:%' v1 snapshot.
    assert b.TAG.startswith('list:')


def test_honest_corrects_toward_cohort_history():
    hist = [('nhl', 'shots_on_goal', 'under', 'Dabble', .85, int(i < 60)) for i in range(100)]
    tab = b.cohort_table(hist)
    h, info = b.honest(tab, 'nhl', 'shots_on_goal', 'under', 'Dabble', .85, .80)
    assert info['n'] == 100 and abs(info['hit'] - .60) < 1e-9
    assert .60 < h < .80


def test_honest_falls_back_to_calibrated_without_history():
    h, info = b.honest(b.cohort_table([]), 'nba', 'assists', 'over', 'Kalshi', .93, .93)
    assert h == .93 and info['n'] == 0


def test_default_is_dabble_only(monkeypatch):
    from feeds import dabble_board
    monkeypatch.setattr(dabble_board, 'latest', lambda: None)
    monkeypatch.setattr(b, 'history', lambda c: [])
    monkeypatch.setattr(b, 'dabble_rows', lambda c, d, n: [])
    called = []
    monkeypatch.setattr(b, 'kalshi_rows', lambda d, n: called.append(1) or [])
    data = b.build(None, '2026-10-29')
    assert not called and data['rules']['venues'] == ['Dabble']
    b.build(None, '2026-10-29', include_kalshi=True)
    assert called


def test_min_honest_filters(monkeypatch):
    row = dict(league='nhl', market='PROP:player_shots_on_goal', selection='under', venue='Dabble', model_prob=.55, cal_p=.55,
               event_id='e', player='P', start_utc='2026-10-30T00:00:00+00:00', _notes=[])
    monkeypatch.setattr(b, 'history', lambda c: [])
    monkeypatch.setattr(b, 'dabble_rows', lambda c, d, n: [dict(row)])
    # This unit test isolates the threshold; admission is tested separately.
    monkeypatch.setattr(b, 'registry_review', lambda rows, now: (rows, []))
    assert b.build(None, '2026-10-29', board_check=False)['rows'] == []
    assert len(b.build(None, '2026-10-29', min_honest=.5, board_check=False)['rows']) == 1


def test_shared_gate_rejects_uncertified_row_after_threshold(monkeypatch):
    row = dict(league='nhl', market='PROP:player_shots_on_goal', selection='under',
               venue='Dabble', model_prob=.55, cal_p=.55, event_id='e', player='P',
               start_utc='2026-10-30T00:00:00+00:00', _notes=[])
    monkeypatch.setattr(b, 'history', lambda c: [])
    monkeypatch.setattr(b, 'dabble_rows', lambda c, d, n: [dict(row)])
    data = b.build(None, '2026-10-29', min_honest=.5, board_check=False)
    assert data['rows'] == []
    assert len(data['registry_rejected']) == 1
