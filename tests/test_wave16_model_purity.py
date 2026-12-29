"""Model confidence and executable ask have independent provenance."""
import json
import sqlite3
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import hc_scanner
import ui_status
from engine import parlay_rules, placeable
from scripts import confident_picks_rebuild


@pytest.mark.parametrize('live', [False, True])
@pytest.mark.parametrize('field', ['p_model', 'hit_prob', 'model_prob', 'p'])
def test_model_only_gates_across_surfaces(field, live):
    row = dict(event_id='1', market='moneyline', ask=.88, live=live,
               mid=.20, implied=.99, live_p=.99, blended_p=.99)
    good = dict(row, **{field: .91})
    bad = dict(row, mid=.92, **{field: .80})
    missing = dict(row, mid=.92)
    for candidate, expected in [(good, True), (bad, False), (missing, False)]:
        assert parlay_rules.admit(candidate)[0] is expected
        assert len(placeable.select([candidate])['rows']) == int(expected)
        assert hc_scanner.scan([candidate])['admitted'] == int(expected)


def test_explicit_model_wins_and_price_cannot_replace_ask():
    row = dict(event_id='1', p_model=.80, hit_prob=.99, p=.99, live=True,
               live_p=.99, blended_p=.99, mid=.92, ask=.88)
    assert not parlay_rules.admit(row)[0]
    assert parlay_rules.normalize(dict(row, p_model=None, hit_prob=.91))['p'] == .91
    for price in ('mid', 'implied', 'venue_implied', 'price'):
        candidate = dict(event_id='1', p_model=.91, **{price: .88})
        assert not parlay_rules.admit(candidate)[0]
        assert placeable.select([candidate])['counts']['admitted'] == 0
        assert hc_scanner.scan([candidate])['admitted'] == 0
    assert parlay_rules.admit(dict(p_model=.91, yes_ask=88))[0]
    cents = placeable.select([dict(p_model=.91, yes_ask=88, venue='Kalshi', venue_price=.99)])
    assert cents['counts']['ask90'] == cents['counts']['admitted'] == 1
    assert cents['rows'][0]['ask'] == .88
    assert not parlay_rules.admit(dict(p_model=.96, ask=.80))[0]


def test_rebuild_model_gate_offline(tmp_path, monkeypatch):
    import daily_top50
    db = tmp_path / 'master.db'
    rows = [dict(event_id=str(i), market='moneyline', p_model=p, mid=.92, ask=.88, start_utc='2099-10-29T00:00:00+00:00')
            for i, p in enumerate((.91, .91, .80))]
    with sqlite3.connect(db) as conn:
        daily_top50.ensure(conn)
        conn.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)',
                     ('list:daily_top50', '2026-10-28', 1, 'frozen', 'fixture', 3, json.dumps(rows), '{}'))
    monkeypatch.setattr(placeable, 'build', lambda *a, **k: dict(placeable.select([]), model_excluded={}))
    report = confident_picks_rebuild.rebuild('2026-10-28', db, tmp_path / 'missing.db', dry_run=True)
    assert [r['p'] for r in report['admitted_legs']] == [.91, .91]
    assert [r['p_model'] for r in report['ranked_legs']] == [.91, .91, .80]
    # Admission does not waive the separate ticket EV floor.
    assert report['paper_tickets'] == []
    assert report['hc']['ticket_failures']['EV below zero floor'] == 1


def test_status_names_our_model_probability(tmp_path):
    with patch.object(ui_status, 'ROOT', tmp_path):
        body = ui_status.confident_picks_card(SimpleNamespace(DB=tmp_path / 'missing.db'), '2026-10-28')
    assert 'Model % = OUR model probability' in body
    assert 'PAPER / not placed' in body
    assert 'market %' not in body.lower()
    import ui_hc_scanner
    from datetime import timezone
    app = SimpleNamespace(DB=tmp_path / 'missing.db', PT=timezone.utc,
                          page=lambda title, body, active: body)
    with patch.object(ui_status, 'ROOT', tmp_path):
        body = ui_hc_scanner.view(app, {'date': ['2026-10-28']})
    assert 'Model % = OUR model probability' in body
    assert 'PAPER / not placed' in body
    assert 'market %' not in body.lower()
