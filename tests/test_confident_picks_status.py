"""Readiness uses saved evidence and never claims execution."""
import json
import sqlite3
from types import SimpleNamespace
from unittest.mock import patch

import daily_top50
import ui_status

DAY = '2026-10-28'


def test_absent_data_stays_unmeasured_and_read_only(tmp_path):
    app = SimpleNamespace(DB=tmp_path / 'missing.db')
    with patch.object(ui_status, 'ROOT', tmp_path):
        body = ui_status.confident_picks_card(app, DAY)
    assert not app.DB.exists()
    for text in ('Confident picks status', 'unmeasured', 'NOT-READY', 'PAPER / not placed',
                 'ranked by OUR Model %', 'No hard model probability', 'starter', '/placeable', '/hc', '/calibration',
                 'Model % is our model probability (p_model / hit_prob)',
                 'Kalshi ask is price only', 'mid is never Model % or confidence',
                 'confidence grade'):
        assert text in body


def test_saved_zero_intersection_lineup_blocker_and_verdict(tmp_path):
    app = SimpleNamespace(DB=tmp_path / 'master.db')
    with sqlite3.connect(app.DB) as c:
        c.executescript(daily_top50.SCHEMA)
        for day, version, rows, params in [
            (DAY, 1, [{'player': 'old'}], {}),
            ('2026-10-27', 1, [{'player': 'yesterday'}], {}),
            (DAY, 2, [], {'counts': {'model89_and_ask90': 0},
                          'excluded': {'<missing lineup>': 4},
                          'near_misses': [{'league': 'nhl', 'player': 'P', 'in_lineup': None}]})]:
            c.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)',
                      ('list:placeable', day, version, 'saved-at', 'test', len(rows), json.dumps(rows), json.dumps(params)))
    folder = tmp_path / 'research/cal89'
    folder.mkdir(parents=True)
    (folder / 'w6_calibration_test.json').write_text(json.dumps({'status': 'NOT-READY', 'generated_at': 'audit-at'}))
    with patch.object(ui_status, 'ROOT', tmp_path), patch('engine.placeable.build', side_effect=AssertionError('no builds')):
        body = ui_status.confident_picks_card(app, DAY)
    assert 'Placeable admitted count: <b>0</b>' in body
    assert 'HC paper ticket count: <b>0</b>' in body
    for text in ('Ranked pregame legs: <b>0</b>', 'No NHL confirmed lineups', '&lt;missing lineup&gt;', 'audit-at', 'Frozen v2'):
        assert text in body
    assert '<missing lineup>' not in body


def test_nonzero_counts_are_paper_estimates(tmp_path):
    app = SimpleNamespace(DB=tmp_path / 'master.db')
    with sqlite3.connect(app.DB) as c:
        c.executescript(daily_top50.SCHEMA)
        c.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)',
                  ('list:placeable', DAY, 1, 'saved-at', 'test', 1, '[{"start_utc":"2099-10-29T02:00:00Z"}]', '{}'))
    with patch.object(ui_status, 'ROOT', tmp_path), patch('hc_scanner.scan', return_value={'combos': [{}, {}]}):
        body = ui_status.confident_picks_card(app, DAY)
    assert 'Placeable admitted count: <b>1</b>' in body
    assert 'HC paper ticket count: <b>2</b>' in body
    assert 'ticket availability does not establish calibrated confidence' in body


def test_newer_empty_rebuild_overrides_nonempty_snapshot(tmp_path):
    app = SimpleNamespace(DB=tmp_path / 'master.db')
    with sqlite3.connect(app.DB) as c:
        c.executescript(daily_top50.SCHEMA)
        c.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)',
                  ('list:placeable', DAY, 1, '2026-10-28T10:00:00+00:00', 'test', 1, '[{"start_utc":"2099-10-29T02:00:00Z"}]', '{}'))
    folder = tmp_path / 'research/cal89'
    folder.mkdir(parents=True)
    (folder / f'confident_board_{DAY}.json').write_text(json.dumps(dict(
        date=DAY, generated_at='2026-10-28T11:00:00+00:00', paper=True, offline=True,
        placeable=dict(rows=[], excluded={'Missing confirmed lineup': 31}), paper_tickets=[],
        readiness=dict(status='EMPTY'))))
    with patch.object(ui_status, 'ROOT', tmp_path), patch('hc_scanner.scan', return_value={'combos': [{}, {}]}):
        body = ui_status.confident_picks_card(app, DAY)
    assert 'SYSTEM READY (offline rebuild completed)' in body
    assert 'quote freshness reevaluated at page render' in body
    assert 'TONIGHT EMPTY' in body
    assert 'Placeable admitted count: <b>0</b>' in body
    assert 'HC paper ticket count: <b>0</b>' in body
    assert 'Missing confirmed lineup: 31' in body


def test_older_rebuild_cannot_hide_newer_placeable_snapshot(tmp_path):
    app = SimpleNamespace(DB=tmp_path / 'master.db')
    with sqlite3.connect(app.DB) as c:
        c.executescript(daily_top50.SCHEMA)
        c.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)',
                  ('list:placeable', DAY, 1, '2026-10-28T12:00:00+00:00', 'test', 1, '[{"start_utc":"2099-10-29T02:00:00Z"}]', '{}'))
    folder = tmp_path / 'research/cal89'
    folder.mkdir(parents=True)
    (folder / f'confident_board_{DAY}.json').write_text(json.dumps(dict(
        date=DAY, generated_at='2026-10-28T11:00:00+00:00', paper=True, offline=True,
        placeable=dict(rows=[], excluded={}), paper_tickets=[])))
    with patch.object(ui_status, 'ROOT', tmp_path), patch('hc_scanner.scan', return_value={'combos': [{}, {}]}):
        body = ui_status.confident_picks_card(app, DAY)
    assert 'PLACEABLE 1' in body
    assert 'TONIGHT EMPTY' not in body


def test_placeable_route_suppresses_old_ticket_rows(tmp_path):
    import ui_placeable
    from zoneinfo import ZoneInfo
    app = SimpleNamespace(DB=tmp_path / 'master.db', PT=ZoneInfo('America/Los_Angeles'),
                          page=lambda title, body, active: body)
    with sqlite3.connect(app.DB) as c:
        c.executescript(daily_top50.SCHEMA)
        c.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)',
                  ('list:placeable', DAY, 1, '2026-10-28T10:00:00+00:00', 'test', 1,
                   '[{"player":"STALE PLAYER"}]', '{}'))
    folder = tmp_path / 'research/cal89'
    folder.mkdir(parents=True)
    (folder / f'confident_board_{DAY}.json').write_text(json.dumps(dict(
        date=DAY, generated_at='2026-10-28T11:00:00+00:00', paper=True, offline=True,
        placeable=dict(rows=[], excluded={}), paper_tickets=[])))
    with patch.object(ui_status, 'ROOT', tmp_path):
        body = ui_placeable.view(app, {'date': [DAY]})
    assert 'TONIGHT EMPTY' in body
    assert 'STALE PLAYER' not in body
    assert 'No frozen legs passed admission' in body


def test_decision_pointers_are_shared_and_documents_are_read_only(tmp_path):
    app = SimpleNamespace(DB=tmp_path / 'missing.db')
    folder = tmp_path / 'research/cal89'
    folder.mkdir(parents=True)
    (folder / 'W6_CALIBRATION_2026-10-28.md').write_text('W6 NOT-READY <evidence>')
    with patch.object(ui_status, 'ROOT', tmp_path):
        body = ui_status.confident_picks_card(app, DAY)
        document = ui_status.view(app, {'doc': ['w6_calibration']})
        missing = ui_status.view(app, {'doc': ['w12_decision']})
    for pointer in ('scripts/nhl_neartip_capture.py', 'doc=w6_calibration',
                    'doc=w12_decision', 'doc=w12_counterfactuals',
                    '/placeable?date=' + DAY, '/hc?date=' + DAY):
        assert pointer in body
    assert 'projected lines do not establish admission' in body
    assert 'W6 NOT-READY &lt;evidence&gt;' in document
    assert 'Saved evidence document unavailable.' in missing
    assert not app.DB.exists()


def test_saved_nhl_counts_and_tip_countdown(tmp_path):
    from datetime import datetime, timezone
    app = SimpleNamespace(DB=tmp_path / 'master.db')
    with sqlite3.connect(app.DB) as c:
        c.execute('CREATE TABLE events(league,away_abbr,home_abbr,start_utc)')
        c.execute("INSERT INTO events VALUES('nhl','PHI','WSH','2026-10-28T23:30:00+00:00')")
    folder = tmp_path / 'research/loop_runs/confident_picks_wave15_test'
    folder.mkdir(parents=True)
    (folder / 'neartip_last.json').write_text(json.dumps(dict(
        day=DAY, at='2026-10-28T20:00:00+00:00', confirmed_in=0, projected=580)))
    with patch.object(ui_status, 'ROOT', tmp_path):
        body = ui_status.nhl_waiting_evidence(app, DAY, datetime(2026, 10, 28, 22, tzinfo=timezone.utc))
    assert 'confirmed_in 0 · projected 580' in body
    assert '04:30 PM PT (90 minutes to tip)' in body


def test_waiting_copy_requires_only_lineup_failures_for_all_numeric_candidates(tmp_path):
    app = SimpleNamespace(DB=tmp_path / 'missing.db')
    folder = tmp_path / 'research/cal89'
    folder.mkdir(parents=True)
    report = dict(date=DAY, generated_at='2026-10-28T20:00:00+00:00', paper=True, offline=True,
                  placeable=dict(rows=[], counts=dict(numeric_admitted=1), near_misses=[dict(
                      combo_rejection_reasons=['Prop requires a starter in the confirmed lineup'],
                      start_utc='2099-01-01T00:00:00+00:00')]), paper_tickets=[])
    path = folder / f'confident_board_{DAY}.json'
    path.write_text(json.dumps(report))
    with patch.object(ui_status, 'ROOT', tmp_path):
        assert 'Waiting on confirmed skaters.' in ui_status.confident_picks_card(app, DAY)
        report['placeable']['near_misses'][0]['combo_rejection_reasons'].append('Other safety gate')
        path.write_text(json.dumps(report))
        assert 'Waiting on confirmed skaters.' not in ui_status.confident_picks_card(app, DAY)


def test_newer_wave_handoff_flips_empty_to_paper_tickets(tmp_path):
    base = tmp_path / 'research/cal89'
    base.mkdir(parents=True)
    wave = tmp_path / 'research/loop_runs/confident_picks_wave15_test'
    wave.mkdir(parents=True)
    report = dict(date=DAY, generated_at='2026-10-28T20:00:00+00:00', paper=True, offline=True,
                  placeable=dict(rows=[]), paper_tickets=[])
    (base / f'confident_board_{DAY}.json').write_text(json.dumps(report))
    report.update(generated_at='2026-10-28T21:00:00+00:00', placeable=dict(rows=[dict(start_utc='2099-10-29T02:00:00Z')]), paper_tickets=[dict(legs=[dict(start_utc='2099-10-29T02:00:00Z')])])
    (wave / f'confident_board_{DAY}.json').write_text(json.dumps(report))
    with patch.object(ui_status, 'ROOT', tmp_path):
        body = ui_status.confident_picks_card(SimpleNamespace(DB=tmp_path / 'missing.db'), DAY)
    assert 'TICKETS NOT-READY (quote freshness)' in body
    assert 'TONIGHT EMPTY' not in body
    assert 'Placeable admitted count: <b>1</b>' in body


def test_section_a_counts_only_confirmation_and_keeps_tonight_empty(tmp_path):
    import ui_placeable
    from zoneinfo import ZoneInfo
    reason = 'Prop requires a starter in the confirmed lineup'
    rows = [dict(combo_rejection_reasons=[reason], starter=True, in_lineup=None),
            dict(combo_rejection_reasons=[reason]),  # unknown role can await confirmation
            dict(combo_rejection_reasons=[reason], starter=False),
            dict(combo_rejection_reasons=[reason], in_lineup=False),
            dict(combo_rejection_reasons=[reason, 'Other safety gate']),
            dict(combo_rejection_reasons=[])]
    for row in rows:
        row['start_utc'] = '2099-10-29T02:00:00Z'
    for row in rows:
        row['start_utc'] = '2099-01-01T00:00:00+00:00'
    folder = tmp_path / 'research/loop_runs/confident_picks_wave19_test'
    folder.mkdir(parents=True)
    report = dict(date=DAY, generated_at='2026-10-28T21:42:58+00:00',
                  paper=True, offline=True, candidates=rows, counts={'A': 999})
    path = folder / 'W4_CANDIDATES.json'
    path.write_text(json.dumps(report))
    base = tmp_path / 'research/cal89'
    base.mkdir(parents=True)
    (base / f'confident_board_{DAY}.json').write_text(json.dumps(dict(
        date=DAY, generated_at=report['generated_at'], paper=True, offline=True,
        placeable=dict(rows=[]), paper_tickets=[])))
    app = SimpleNamespace(DB=tmp_path / 'missing.db', PT=ZoneInfo('America/Los_Angeles'),
                          page=lambda title, body, active: body)
    with patch.object(ui_status, 'ROOT', tmp_path):
        for body in (ui_status.confident_picks_card(app, DAY),
                     ui_placeable.view(app, {'date': [DAY]})):
            assert 'Section A candidates (PAPER / not admitted): <b>2</b>' in body
            assert 'TONIGHT EMPTY' in body
            assert 'Placeable admitted count: <b>0</b>' in body
            assert 'Model % = OUR model probability' in body
            assert report['generated_at'] in body
        assert 'unmeasured' in ui_status.section_a_evidence('2026-10-29')
        report.update(generated_at='2026-10-28T22:00:00+00:00', candidates=[])
        newer = tmp_path / 'research/loop_runs/confident_picks_wave20_test'
        newer.mkdir()
        (newer / path.name).write_text(json.dumps(report))
        assert '<b>0</b>' in ui_status.section_a_evidence(DAY)
        (newer / path.name).write_text('{broken')
        assert '<b>2</b>' in ui_status.section_a_evidence(DAY)
    assert not app.DB.exists()


def test_current_ranking_surfaces_below_old_gate_and_excludes_live(tmp_path):
    app = SimpleNamespace(DB=tmp_path / 'missing.db')
    base = dict(event_id='future', player='Below gate', market='PROP:SOG',
                selection='over', line=1.5, model_p=.87, ask=.95,
                starter=True, in_lineup=True, start_utc='2099-10-29T02:00:00Z')
    board = dict(rows=[], candidate_rows=[base, dict(base, player='Higher', model_p=.93),
                                         dict(base, player='Live excluded', live=True)])
    saved = dict(placeable=board, generated_at='saved', paper_tickets=[])
    with patch.object(ui_status, 'ROOT', tmp_path), patch.object(ui_status, 'latest_rebuild', return_value=saved):
        body = ui_status.confident_picks_card(app, DAY)
    current = body.split('<details>')[0]
    assert '87.0%' in current and '93.0%' in current
    assert current.index('Higher') < current.index('Below gate')
    assert 'Live excluded' not in current
    assert 'minutes to tip' in current
    assert 'TONIGHT EMPTY' not in current
