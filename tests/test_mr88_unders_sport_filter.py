"""MR-88 regression: per-sport diagnostic unders files must not carry other sports' rows."""
import diagnostic_lists as dl
import unders_list


def _board():
    rows = [dict(league='nba', rank=1, player='A'), dict(league='nba', rank=2, player='B'),
            dict(league='nfl', rank=3, player='C'), dict(league='NHL', rank=4, player='D')]
    return dict(rows=rows, rules={}, empty_reason=None)


def _patch(monkeypatch):
    monkeypatch.setattr(dl, 'dabble_quote_candidates', lambda *a, **k: [])
    monkeypatch.setattr(dl, 'score_model', lambda rows, *a, **k: rows)
    monkeypatch.setattr(unders_list, 'build', lambda *a, **k: _board())


def test_nfl_and_nhl_diagnostic_unders_drop_nba_rows(monkeypatch):
    _patch(monkeypatch)
    for sport in ('nfl', 'nhl'):
        data = dl.build_unders(None, '2026-12-25', sport=sport)
        assert data['sport'] == sport
        assert data['tag'] == f'diagnostic:unders:{sport}'
        assert [r['league'].lower() for r in data['rows']] == [sport]
        assert [r['rank'] for r in data['rows']] == [1]
        assert data['sport_filter']['dropped_other_sport_rows'] == 3


def test_nba_diagnostic_unders_keeps_only_nba(monkeypatch):
    _patch(monkeypatch)
    data = dl.build_unders(None, '2026-12-25', sport='nba')
    assert [r['player'] for r in data['rows']] == ['A', 'B']
    assert [r['rank'] for r in data['rows']] == [1, 2]


def test_all_sport_diagnostic_unders_keeps_every_league(monkeypatch):
    _patch(monkeypatch)
    data = dl.build_unders(None, '2026-12-25', sport='all')
    assert len(data['rows']) == 4
    assert 'sport_filter' not in data


def test_empty_after_sport_filter_has_reason(monkeypatch):
    monkeypatch.setattr(dl, 'dabble_quote_candidates', lambda *a, **k: [])
    monkeypatch.setattr(dl, 'score_model', lambda rows, *a, **k: rows)
    monkeypatch.setattr(unders_list, 'build', lambda *a, **k: dict(rows=[dict(league='nba', rank=1)], rules={}, empty_reason=None))
    data = dl.build_unders(None, '2026-12-25', sport='nfl')
    assert data['rows'] == []
    assert data['empty_reason']
