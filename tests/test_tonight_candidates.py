from engine.placeable import select
from scripts.tonight_candidates import candidates, classify


def leg(**updates):
    return dict(dict(league='nhl', event_id='tonight', player='Skater', market='PROP:SOG',
                     selection='over', line=.5, p_model=.91, ask=.8,
                     pregame_starter=None, in_lineup=None, start_utc='2099-10-29T00:00:00+00:00'), **updates)


def test_sections_keep_all_other_gates():
    assert classify(leg()) == 'A'
    assert classify(leg(pregame_starter=False)) == 'OTHER'
    assert classify(leg(blowout_high=True)) == 'OTHER'
    assert classify(leg(ask=.7)) == 'OTHER'
    assert classify(leg(ask=.95)) == 'B'
    assert classify(leg(p_model=.88)) == 'C'


def test_exhaustive_dump_and_model_provenance():
    board = select([leg(p_model=.88, mid=.99, venue_implied=.99) for _ in range(75)])
    assert len(board['near_misses']) == 50
    rows = candidates({'placeable': board})
    assert len(rows) == 75
    assert all(r['model_p'] == .88 and r['section'] == 'C' and r['model_percent_source'] == 'p_model' for r in rows)


def test_placeable_renders_our_model_not_mid(tmp_path, monkeypatch):
    import sqlite3
    from types import SimpleNamespace
    from zoneinfo import ZoneInfo
    import ui_placeable
    import ui_status
    db = tmp_path/'master.db'
    sqlite3.connect(db).close()
    board = select([leg(p_model=.89123, mid=.99999)])
    saved = dict(placeable=board, generated_at='2026-10-28T21:00:00+00:00')
    monkeypatch.setattr(ui_status, 'latest_rebuild', lambda *a: saved)
    monkeypatch.setattr(ui_status, 'confident_picks_card', lambda *a: 'EMPTY')
    app = SimpleNamespace(DB=db, PT=ZoneInfo('America/Los_Angeles'), page=lambda title, body, nav: body)
    html = ui_placeable.view(app, {'date':['2026-10-28']})
    assert '89.1%' in html
    assert '100.0%' not in html
    assert 'Tonight candidate evidence' in html
    assert 'EMPTY' in html
