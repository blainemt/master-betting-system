import json
import math
import sqlite3

import pytest

import hc_scanner as hc
from engine import parlay_rules


def leg(i, **changes):
    return dict(dict(event_id=str(i), market='moneyline', selection='home',
                     p_model=.94, ask=.85, start_utc='2099-10-29T00:00:00+00:00'), **changes)


def test_combos_follow_shared_rules_and_prefer_joint_hit():
    result = hc.scan([leg(i, p_model=.96 - i * .005) for i in range(6)])
    assert result['paper'] and result['tag'] == 'paper:hc_scan'
    assert [c['n_legs'] for c in result['combos']] == [2, 3, 4]
    for combo in result['combos']:
        assert not parlay_rules.combo_reasons(combo['legs'])
        assert combo['joint_p'] == pytest.approx(math.prod(r['p'] for r in combo['legs']))
        assert combo['kalshi_return_10'] == pytest.approx(10 * combo['kalshi_decimal'])
    assert result['combos'][0]['dabble_reference']['all_in'][0] == 30
    assert result['combos'][1]['dabble_reference']['hedge'][1] == 12.5


def test_failures_and_empty_state():
    result = hc.scan([leg(1, p_model=.88), leg(2, ask=.91), leg(3, ask=.70),
                      leg(4, p_model=None), leg(5, ask=None)])
    assert not result['combos'] and result['admitted'] == 0
    assert len(result['failures']) >= 3
    assert 'not relaxed' in result['message']
    assert not hc.scan([])['combos']
    assert not hc.scan([leg(1)])['combos']


def test_boundaries_and_actual_model_over_blended():
    assert hc.scan([leg(1, p_model=.89, ask=.74), leg(2, p_model=.89, ask=.74)])['combos']
    assert hc.scan([leg(1, p_model=.95, ask=.90), leg(2, p_model=.95, ask=.90)])['admitted'] == 2
    row = leg(1, p_model=.88, hit_prob=.99)
    assert hc.scan([row])['admitted'] == 0
    row = dict(event_id='1', model_prob=.88, hit_prob=.99, venue='Kalshi', venue_price=.85)
    assert hc.scan([row])['admitted'] == 0
    assert hc.adapt(dict(event_id='1', hit_prob=.94, yes_ask=85))['ask'] == .85


def test_correlation_duplicates_and_lineup_fail_closed():
    rows = [leg(1, player='A'), leg(2, player='A', starter=True, in_lineup=True),
            leg(3, player='A', starter=True, in_lineup=True)]
    result = hc.scan(rows)
    assert result['admitted'] == 2 and not result['combos']
    assert result['ticket_failures']['At most one leg per player'] == 1
    assert hc.scan([leg(1), leg(1)])['admitted'] == 1
    result = hc.scan([leg(1, market=f'market{i}') for i in range(3)])
    assert max(c['n_legs'] for c in result['combos']) == 2
    assert result['ticket_failures']['At most two legs per game']


def test_nonfinite_and_ev_failures():
    for value in (float('nan'), float('inf'), True, '0.94'):
        assert hc.scan([leg(1, p_model=value)])['admitted'] == 0
    result = hc.scan([leg(1, p_model=.89, ask=.90), leg(2, p_model=.89, ask=.90)])
    assert result['admitted'] == 2 and not result['combos']
    assert result['ticket_failures']['EV below zero floor']


@pytest.mark.parametrize('evidence', [dict(pregame_starter=True), dict(in_lineup=True),
                                    dict(pregame_starter=True, in_lineup=True)])
def test_frozen_lineup_evidence_populates_paper_tickets(evidence):
    rows = [leg(i, player=f'Player {i}', **evidence) for i in range(5)]
    original = [dict(row) for row in rows]
    result = hc.scan(rows)
    assert result['admitted'] == 5
    assert [c['n_legs'] for c in result['combos']] == [2, 3, 4]
    assert rows == original
    for combo in result['combos']:
        assert not parlay_rules.combo_reasons(combo['legs'])
        assert all(r['hc_lineup_evidence'] for r in combo['legs'])
    # The shared admission contract remains strict outside the paper adapter.
    if evidence != dict(pregame_starter=True, in_lineup=True):
        assert not parlay_rules.admit(rows[0])[0]


@pytest.mark.parametrize('evidence', [dict(), dict(pregame_starter=None, in_lineup=None),
    dict(pregame_starter='True'), dict(in_lineup=1), dict(starter=True, core=True, starter_rate=1),
    dict(pregame_starter=True, in_lineup=False), dict(pregame_starter=False, in_lineup=True),
    dict(pregame_starter=True, starter=False), dict(in_lineup=True, starter=False),
    dict(pregame_starter=True, live=True, mid=.90)])
def test_paper_lineup_missing_conflicting_or_live_stays_closed(evidence):
    result = hc.scan([leg(1, player='A', **evidence)])
    assert result['admitted'] == 0
    assert result['failures']['Prop requires a starter in the confirmed lineup'] == 1


@pytest.mark.parametrize('changes', [dict(p_model=.88), dict(ask=.91), dict(ask=.70),
    dict(b2b=True), dict(core=False), dict(blowout_high=True)])
def test_paper_lineup_does_not_bypass_other_gates(changes):
    assert hc.scan([leg(1, player='A', pregame_starter=True, **changes)])['admitted'] == 0


def test_frozen_reader_exact_date_latest_version_read_only(tmp_path):
    path = tmp_path / 'frozen.db'
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE list_snapshots(tag, list_date, version, created_at, rows_json)')
        for tag, day, version, row in [('list:alt50:all', '2026-10-28', 1, leg(1)),
                ('list:alt50:all', '2026-10-28', 2, leg(2)),
                ('list:alt50:all', '2026-10-27', 1, leg(3)),
                ('list:unders', '2026-10-28', 1, leg(4))]:
            c.execute('INSERT INTO list_snapshots VALUES(?,?,?,?,?)', (tag, day, version, 'frozen', json.dumps([row])))
    before = path.read_bytes()
    rows, sources = hc.load_frozen(path, '2026-10-28')
    assert [r['event_id'] for r in rows] == ['2']
    assert sources[0]['version'] == 2
    assert path.read_bytes() == before
    assert hc.load_frozen(tmp_path / 'missing.db', '2026-10-28') == ([], [])
    assert not (tmp_path / 'missing.db').exists()


def test_offline_and_ui_escape(monkeypatch):
    import socket
    import ui_hc_scanner
    monkeypatch.setattr('ui_status.latest_rebuild', lambda *args: None)
    from datetime import timezone
    from types import SimpleNamespace
    def forbidden(*args, **kwargs):
        raise AssertionError('Network forbidden')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(hc, 'load_frozen', lambda *args: ([leg(1, market='<script>'), leg(2)], []))
    app = SimpleNamespace(DB='unused', PT=timezone.utc, page=lambda title, body, active: body)
    output = ui_hc_scanner.view(app, {'date': ['2026-10-28']})
    assert '&lt;script&gt;' in output and '<script>' not in output
    assert 'paper:hc_scan' in output
    assert '<form method="get"' in output


def test_bounded_search_is_disclosed():
    result = hc.scan([leg(i) for i in range(5)], pool_limit=3)
    assert result['truncated'] and result['searched'] == 3
    with pytest.raises(ValueError):
        hc.scan([], pool_limit=100)


def lineup_db():
    c = sqlite3.connect(':memory:')
    c.execute('CREATE TABLE lineup_snapshot(league,event_id,team,player,starter,status,fetched_at)')
    return c


@pytest.mark.parametrize('status,n,stamp,expected', [
    ('confirmed', 5, '2026-10-28T18:00:00+00:00', True),
    ('projected', 5, '2026-10-28T18:00:00+00:00', None),
    ('confirmed', 4, '2026-10-28T18:00:00+00:00', None),
    ('confirmed', 5, '2026-10-28T20:00:00+00:00', None),
    ('confirmed', 5, '2026-10-28T21:00:00+00:00', None)])
def test_freeze_confirmed_five_and_scan(status, n, stamp, expected):
    from engine.blowout import freeze_lineup
    c = lineup_db()
    c.executemany('INSERT INTO lineup_snapshot VALUES(?,?,?,?,?,?,?)',
        [('nba', '1', 'Team', f'Player {i}', 1, status, stamp) for i in range(n)])
    row = leg(1, league='nba', player='Player 0',
              shown_at='2026-10-28T19:00:00+00:00', start_utc='2026-10-28T20:00:00+00:00')
    stamped = freeze_lineup(row, c)
    assert stamped.get('pregame_starter') is expected
    assert stamped.get('in_lineup') is expected
    assert hc.scan([stamped])['admitted'] == int(expected is True)
    assert 'pregame_starter' not in row
    c.close()


def test_confirmed_bench_and_missing_recorder_fail_closed():
    from engine.blowout import freeze_lineup
    c = lineup_db()
    entries = [(f'Player {i}', 1) for i in range(5)] + [('Bench', 0)]
    c.executemany('INSERT INTO lineup_snapshot VALUES(?,?,?,?,?,?,?)',
        [('nba', '1', 'Team', player, starter, 'confirmed', '2026-10-28T18:00:00+00:00')
         for player, starter in entries])
    row = leg(1, league='nba', player='Bench', shown_at='2026-10-28T19:00:00+00:00',
              start_utc='2026-10-28T20:00:00+00:00')
    stamped = freeze_lineup(row, c)
    assert stamped['pregame_starter'] is False and stamped['in_lineup'] is False
    assert hc.scan([stamped])['admitted'] == 0
    assert freeze_lineup(row, sqlite3.connect(':memory:')) == row


def test_lineup_changes_freeze_hash():
    import daily_top50
    row = leg(1)
    assert daily_top50.content_sha([row]) != daily_top50.content_sha([dict(row, pregame_starter=True, in_lineup=True)])


def test_placeable_snapshot_is_scanned(tmp_path):
    path = tmp_path / 'placeable.db'
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE list_snapshots(tag, list_date, version, created_at, rows_json)')
        rows = [leg(i, player=f'Starter {i}', pregame_starter=True, in_lineup=True) for i in range(2)]
        c.execute('INSERT INTO list_snapshots VALUES(?,?,?,?,?)',
                  ('list:placeable', '2026-10-28', 1, 'frozen', json.dumps(rows)))
    rows, _ = hc.load_frozen(path, '2026-10-28')
    result = hc.scan(rows)
    assert result['admitted'] == 2 and len(result['combos']) == 1


def test_ui_zero_admitted_diagnoses_before_returns(monkeypatch):
    import ui_hc_scanner
    monkeypatch.setattr('ui_status.latest_rebuild', lambda *args: None)
    from datetime import timezone
    from types import SimpleNamespace
    monkeypatch.setattr(hc, 'load_frozen', lambda *args: ([leg(1, player='Unknown')], []))
    app = SimpleNamespace(DB='unused', PT=timezone.utc, page=lambda title, body, active: body)
    output = ui_hc_scanner.view(app, {'date': ['2026-10-28']})
    assert 'No ticket was created' in output
    assert '<strong>1</strong>' in output
    assert 'href="#hc-rules"' in output and 'id="hc-rules"' in output
    assert 'Tradeoffs at $10' not in output and '<table>' not in output


@pytest.mark.parametrize('n', [2, 3, 4])
def test_nhl_nba_placeable_paper_ticket_end_to_end(tmp_path, monkeypatch, n):
    from datetime import timezone
    from types import SimpleNamespace
    from engine.placeable import select
    import socket
    import ui_hc_scanner
    import ui_placeable

    def forbidden(*args, **kwargs):
        raise AssertionError('Paper tickets must stay offline')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr('ui_status.latest_rebuild', lambda *args: None)
    candidates = [leg(i, league='nhl' if i % 2 == 0 else 'nba',
                      player=f'Confirmed starter {i}', market='PROP:SOG' if i % 2 == 0 else 'PROP:PTS',
                      selection='over', line=0.5, pregame_starter=True, in_lineup=True)
                  for i in range(n)]
    admitted = select(candidates)['rows']
    assert len(admitted) == n
    path = tmp_path / 'mixed_sports.db'
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE list_snapshots(tag, list_date, version, created_at, rows_json, params_json)')
        c.execute('INSERT INTO list_snapshots VALUES(?,?,?,?,?,?)',
                  ('list:placeable', '2026-10-28', 1, 'frozen', json.dumps(admitted), '{}'))
    before = path.read_bytes()
    rows, sources = hc.load_frozen(path, '2026-10-28')
    assert sources[0]['tag'] == 'list:placeable'
    result = hc.scan(rows)
    assert sorted(c['n_legs'] for c in result['combos']) == list(range(2, n + 1))
    for combo in result['combos']:
        assert parlay_rules.combo_reasons(combo['legs']) == []
        assert combo['joint_p'] == pytest.approx(.94 ** combo['n_legs'])
        assert combo['kalshi_return_10'] == pytest.approx(
            10 * parlay_rules.quote_estimate([.85] * combo['n_legs'])['est_payout_multiple'])
    app = SimpleNamespace(DB=path, PT=timezone.utc, page=lambda title, body, active: body)
    for view in (ui_hc_scanner.view, ui_placeable.view):
        output = view(app, {'date': ['2026-10-28']})
        assert 'PAPER ticket / not placed' in output
        assert 'joint_p: 88.4%' in output
        assert f"Estimated $10 return: ${result['combos'][0]['kalshi_return_10']:.2f}" in output
        assert all(f'Confirmed starter {i}' in output for i in range(n))
    assert path.read_bytes() == before
