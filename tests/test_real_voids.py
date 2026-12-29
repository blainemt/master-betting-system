import contextlib
import io
import json
import sqlite3
from types import SimpleNamespace
from unittest.mock import patch

import edge_log
from models.iterate import grade_pending, metrics
from models import real_entries, real_kalshi
from models.real_voids import CHECK, FLAG, participation


def box(name='Active', minutes='12'):
    return {'boxscore': {'players': [
        {'statistics': [{'labels': ['MIN', 'PTS'], 'athletes': [
            {'athlete': {'displayName': name}, 'stats': [minutes, '0']}]}]},
        {'statistics': [{'labels': ['MIN'], 'athletes': [
            {'athlete': {'displayName': 'Opponent'}, 'stats': ['20']}]}]}]}}


def test_participation():
    assert participation(box(), 'Absent') == 'dnp'
    assert participation(box('Player', '0:00'), 'Player') == 'dnp'
    assert participation(box('Player'), 'Player') == 'played'  # zero points is not DNP
    assert participation(None, 'Absent') == 'unknown'
    assert participation({'boxscore': {'players': []}}, 'Absent') == 'unknown'
    assert participation({'boxscore': {'players': box()['boxscore']['players'][:1]}}, 'Absent') == 'unknown'


def ledger(tmp_path, venue, names, results=None, status='final', teams=None):
    c = sqlite3.connect(tmp_path / 'ledger.db'); c.row_factory = sqlite3.Row
    edge_log.init(c)
    c.execute('CREATE TABLE events(event_id TEXT, completed INTEGER, status TEXT, league TEXT)')
    c.execute('INSERT INTO events VALUES(?,?,?,?)', ('game', int(status == 'final'), status, 'nba'))
    ids = []
    for i, name in enumerate(names):
        cur = c.execute('INSERT INTO pick_log(player,event_id,market,line,selection,venue,ticket_key,leg_key,result) VALUES(?,?,?,?,?,?,?,?,?)',
                        (name, 'game', 'PROP:player_points', 1.5, 'over', venue, 'real:test', str(i), results[i] if results else None))
        ids.append(cur.lastrowid)
    entry = dict(id='test', legs=[dict(player=n, line=1.5, market='PROP:player_points') for n in names], max_payout=100, market_ticker='test')
    if teams:
        for leg, team in zip(entry['legs'], teams):
            leg['team'] = team
    mode = real_kalshi.MODE if venue == 'Kalshi' else 'real:hedge'
    c.execute('INSERT INTO ticket_log(venue,mode,size,stake,legs_ids_json,rules_json) VALUES(?,?,?,?,?,?)',
              (venue, mode, len(ids), 10, json.dumps(ids), json.dumps(entry)))
    a = SimpleNamespace(db=lambda: c, _box={'game': box()}, grade=lambda r,e: 'win', box_stat=lambda e,p,s: 0)
    return a, c


def grade(a, tmp_path):
    with patch.object(real_entries, 'load'), patch.object(real_kalshi, 'load'), patch.dict('os.environ', MB_DATA_DIR=str(tmp_path)), contextlib.redirect_stdout(io.StringIO()):
        grade_pending(a)
        return real_kalshi.report(a, tmp_path), real_entries.report(a, tmp_path)


def test_kalshi_dnp_combo(tmp_path):
    a, c = ledger(tmp_path, 'Kalshi', ['Absent', 'Active'])
    kalshi, _ = grade(a, tmp_path)
    assert kalshi[0]['status'] == 'pending'
    assert kalshi[0]['leg_status'] == FLAG
    assert kalshi[0]['payout'] is None
    assert kalshi[0]['legs'][0]['result'] == CHECK
    assert c.execute('SELECT result FROM ticket_log').fetchone()[0] is None
    assert metrics(kalshi[0]['legs'], 'model_prob')['n'] == 0  # missing probabilities excluded
    grade(a, tmp_path)  # idempotent


def test_dabble_hedge_dnp(tmp_path):
    a, c = ledger(tmp_path, 'Dabble', ['Absent', 'Active', 'Opponent'])
    _, dabble = grade(a, tmp_path)
    assert dabble[0]['status'] == FLAG
    assert dabble[0]['legs'][0]['result'] == 'void'
    assert dabble[0]['active_size'] == 2
    assert dabble[0]['effective_mode'] == 'all_in'
    assert dabble[0]['payout'] is None
    assert c.execute('SELECT result FROM ticket_log').fetchone()[0] == FLAG


def test_dabble_refund(tmp_path):
    a, c = ledger(tmp_path, 'Dabble', ['Absent', 'Active'])
    _, dabble = grade(a, tmp_path)
    assert dabble[0]['status'] == 'refunded'
    assert dabble[0]['payout'] == 10


def test_zero_minutes(tmp_path):
    a, c = ledger(tmp_path, 'Kalshi', ['Active'])
    a._box['game'] = box('Active', '0')
    assert grade(a, tmp_path)[0][0]['legs'][0]['result'] == CHECK


def test_missing_box_pending(tmp_path):
    a, c = ledger(tmp_path, 'Kalshi', ['Active'])
    a._box.clear()
    assert grade(a, tmp_path)[0][0]['status'] == 'pending'


def test_postponed_flagged(tmp_path):
    a, c = ledger(tmp_path, 'Dabble', ['Active'], status='postponed')
    entry = grade(a, tmp_path)[1][0]
    assert entry['status'] == FLAG
    assert entry['legs'][0]['result'] == CHECK
    assert entry['payout'] is None


def test_box_win_loss_keeps_venue_pending(tmp_path):
    a, c = ledger(tmp_path, 'Kalshi', ['Active'], results=['win'])
    result = grade(a, tmp_path)[0][0]
    assert result['status'] == 'pending' and result['leg_status'] == 'won'
    assert c.execute('SELECT payout FROM ticket_log').fetchone()[0] is None
    c.execute("UPDATE pick_log SET result='loss'")
    result = grade(a, tmp_path)[0][0]
    assert result['status'] == 'pending' and result['leg_status'] == 'lost'
    assert c.execute('SELECT payout FROM ticket_log').fetchone()[0] is None


def test_box_loss_keeps_unknown_scalar_pending(tmp_path):
    a, c = ledger(tmp_path, 'Kalshi', ['Absent', 'Active'], results=[CHECK, 'loss'])
    result = grade(a, tmp_path)[0][0]
    assert result['status'] == 'pending' and result['leg_status'] == 'lost'


def test_void_excluded_from_metrics():
    rows = [dict(result=r, model_prob=.5) for r in ('win', 'loss', 'void', CHECK)]
    assert metrics(rows, 'model_prob')['n'] == 2


def test_cached_disk_box_and_normal_loss(tmp_path):
    a, c = ledger(tmp_path, 'Kalshi', ['Active'])
    a._box.clear()
    folder = tmp_path / 'raw/nba_box'
    folder.mkdir(parents=True)
    (folder / 'game.json').write_text(json.dumps(box()['boxscore']))
    a.grade = lambda r, e: 'loss'
    result = grade(a, tmp_path)[0][0]
    assert result['status'] == 'pending' and result['leg_status'] == 'lost'
    assert a._box['game'] == box()


def test_explicit_dnp_row():
    data = box()
    row = data['boxscore']['players'][0]['statistics'][0]['athletes'][0]
    row.update(didNotPlay=True, stats=[])
    assert participation(data, 'Active') == 'dnp'


def test_dabble_remaining_single_team_refund(tmp_path):
    a, c = ledger(tmp_path, 'Dabble', ['Absent', 'Active', 'Opponent'], teams=['other', 'same', 'same'])
    result = grade(a, tmp_path)[1][0]
    assert result['status'] == 'refunded'
    assert result['payout'] == 10


def test_both_real_kalshi_combos_load(tmp_path):
    c = sqlite3.connect(tmp_path / 'l.db'); c.row_factory = sqlite3.Row
    edge_log.init(c)
    c.execute('CREATE TABLE events(event_id TEXT, home TEXT, away TEXT, start_utc TEXT)')
    a = SimpleNamespace(db=lambda: c)
    # Two synthetic archives retain size/in-game coverage without reading live bets.
    entries = []
    for index, size in enumerate((14, 43)):
        legs = [dict(who=f'Player {i}', market='PROP:player_points', strike='10+',
                     game='Away @ Home', start_utc='2026-10-21T23:00:00+00:00',
                     hit_prob=.91, yes_ask=85, kalshi_ticker=f'KX-{index}-{i}',
                     placed_in_game=index == 1 and i < 11) for i in range(size)]
        leg_path = tmp_path / f'legs-{index}.json'
        leg_path.write_text(json.dumps(legs))
        entries.append(dict(tag='real:test', id=str(index), legs_file=str(leg_path),
                            placed_at='2026-10-21T22:00:00+00:00', source='fixture',
                            stake=10, max_payout=100, market_ticker=f'COMBO-{index}'))
    path = tmp_path / 'combos.jsonl'
    path.write_text(''.join(json.dumps(e) + '\n' for e in entries))
    real_kalshi.load(a, path); real_kalshi.load(a, path)  # idempotent
    tickets = c.execute('SELECT * FROM ticket_log WHERE mode=?', (real_kalshi.MODE,)).fetchall()
    assert sorted(t['size'] for t in tickets) == [14, 43]
    live = c.execute("SELECT count(*) FROM pick_log WHERE flags LIKE '%placed_in_game%'").fetchone()[0]
    assert live == 11
    with patch.dict('os.environ', MB_DATA_DIR=str(tmp_path)), contextlib.redirect_stdout(io.StringIO()):
        out = real_kalshi.report(a, tmp_path)
    assert {e['status'] for e in out} == {'pending'} and len(out) == 2


def nfl_box(stats=('0', '0'), category='receiving'):
    return {'boxscore': {'players': [{'statistics': [{'name': category,
        'labels': ['REC', 'YDS'], 'athletes': [
            {'athlete': {'displayName': 'Player'}, 'stats': list(stats)}]}]}]}}


def test_nfl_explicit_zero_and_no_inferred_zero():
    from models.real_voids import nfl_pending_decision
    row = dict(player='Player', market='PROP:player_reception_yds', selection='under', line=.5)
    event = dict(completed=True)
    assert nfl_pending_decision(row, event, nfl_box())['result'] == 'win'
    assert nfl_pending_decision(dict(row, selection='over'), event, nfl_box())['result'] == 'loss'
    assert nfl_pending_decision(dict(row, line=0), event, nfl_box())['result'] == 'push'
    assert nfl_pending_decision(row, dict(completed=False), nfl_box())['result'] is None
    for data in (None, nfl_box(category='rushing'), nfl_box(stats=('0', '--')),
                 nfl_box(stats=('0', 'NaN')), nfl_box(stats=('0',)),
                 nfl_box(category='snapCounts')):
        assert nfl_pending_decision(row, event, data)['result'] is None
    assert nfl_pending_decision(dict(row, player='Absent'), event, nfl_box())['result'] is None
    assert nfl_pending_decision(dict(row, market='PROP:player_assists'), event, nfl_box())['classification'] == 'wrong_sport_market'


def test_nfl_real_missing_player_never_void():
    from models.real_voids import grade_real
    a = SimpleNamespace(_box={'game': box()})
    row = dict(venue='Dabble', ticket_key='real', player='Absent', market='PROP:player_receptions', line=.5, selection='under')
    assert grade_real(a, row, dict(event_id='game', completed=True, league='nfl'), '') == (True, None, None)


def test_nfl_conflicting_values_and_combined_players():
    from models.real_voids import nfl_box_evidence
    data = nfl_box()
    data['boxscore']['players'] += nfl_box(stats=('1', '5'))['boxscore']['players']
    assert nfl_box_evidence(data, 'Player', 'PROP:player_reception_yds')['actual'] is None
    assert nfl_box_evidence(nfl_box(), 'Player & Other', 'PROP:player_receptions')['actual'] is None


def test_nfl_report_readonly_and_quarantine_idempotent(tmp_path):
    from scripts.classify_nfl_pending import report, AUDIT, FLAGS
    import re
    path = tmp_path / 'audit.db'
    ids = [int(x) for x in re.findall(r'^\| (\d+) \|', AUDIT.read_text(), re.M)]
    c = sqlite3.connect(path)
    c.execute('CREATE TABLE events(event_id TEXT, league TEXT, completed INTEGER)')
    c.execute("INSERT INTO events VALUES('401873010','nfl',1)")
    c.execute('CREATE TABLE pick_log(id INTEGER,league TEXT,event_id TEXT,player TEXT,market TEXT,selection TEXT,line REAL,result TEXT,flags TEXT)')
    for ident in ids:
        c.execute('INSERT INTO pick_log VALUES(?,?,?,?,?,?,?,?,?)',
                  (ident, 'nfl', '401873010', 'Player', 'PROP:player_assists', 'over', .5, None, '["existing"]'))
    c.commit()
    before = path.read_bytes()
    assert report(path)['counts'] == {'wrong_sport_market': 38}
    assert path.read_bytes() == before
    report(path, quarantine=True)
    report(path, quarantine=True)
    rows = c.execute('SELECT result,flags FROM pick_log').fetchall()
    assert all(result is None and json.loads(flags) == ['existing'] + FLAGS for result, flags in rows)
    c.close()
