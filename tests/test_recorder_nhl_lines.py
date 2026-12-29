import json
import os
from pathlib import Path
from datetime import datetime, timezone

import pytest
from recorder.nhl_lines import published_lines
from recorder.sources import Sources
from recorder.storage import connect

NOW = datetime(2026, 10, 28, 18, tzinfo=timezone.utc)
EVENT = dict(league='nhl', event_id='master-1', home='Boston Bruins', away='New York Rangers',
             home_abbr='BOS', away_abbr='NYR', start_utc='2026-10-28T23:00:00Z')


def html(label='expected'):
    return '''<div data-gamedate="2026-10-28"></div><div class="lineup is-nhl">
    <div class="lineup__abbr">NYR</div><div class="lineup__abbr">BOS</div>
    <div class="lineup__time">7:00 PM ET</div><ul class="lineup__list is-home">
    <li><div class="lineup__status is-'''+label+'''">Confirmed Lines</div></li>
    <li><div class="lineup__pos">C</div><a title="Active Skater" href="/hockey/player/active-1">A</a></li>
    <li><div class="lineup__pos">G</div><a title="Goalie" href="/hockey/player/goalie-2">G</a></li>
    <li class="lineup__title">Injuries</li>
    <li><a title="Scratch" href="/hockey/player/scratch-3">S</a><span class="lineup__inj">Healthy Scratch</span></li>
    <li><a title="Injured" href="/hockey/player/injured-4">I</a><span class="lineup__inj">Out</span></li></ul></div>'''


@pytest.mark.parametrize('label,status', [('confirmed','confirmed'), ('expected','projected'),
                                        ('projected','projected'), ('unconfirmed','projected')])
def test_published_status_and_scratch(label,status):
    rows=published_lines(html(label),[EVENT],NOW,NOW.isoformat())
    assert rows == [dict(event_id='master-1',team='Boston Bruins',player='Active Skater',starter=1,status=status),
                    dict(event_id='master-1',team='Boston Bruins',player='Scratch',starter=0,status='confirmed')]


@pytest.mark.parametrize('events', [[EVENT,dict(EVENT,event_id='ambiguous')],
                                    [dict(EVENT,start_utc='2026-10-29T23:00:00Z')],
                                    [dict(EVENT,home_abbr='TOR')]])
def test_fail_closed_match(events):
    assert published_lines(html('confirmed'),events,NOW,NOW.isoformat()) == []


def test_late_or_missing_date():
    assert not published_lines(html(),[EVENT],NOW,'2026-10-28T23:01:00Z')
    assert not published_lines(html().replace('data-gamedate','other'),[EVENT],NOW,NOW.isoformat())


class FixtureClient:
    def get(self,url):
        if '/schedule/' in url:
            return json.dumps({'gameWeek':[{'date':'2026-10-28','games':[
                {'id':7,'startTimeUTC':EVENT['start_utc'],'homeTeam':{'id':1,'abbrev':'BOS'},
                 'awayTeam':{'id':2,'abbrev':'NYR'}}]}]}).encode()
        return json.dumps({'rosterSpots':[
            {'teamId':1,'positionCode':'C','firstName':{'default':'Active'},'lastName':{'default':'Skater'}},
            {'teamId':1,'positionCode':'G','firstName':{'default':'A'},'lastName':{'default':'Goalie'}}]}).encode()


def test_nhl_roster_is_unknown_and_raw_saved():
    c=connect(':memory:')
    assert Sources(c,FixtureClient(),NOW,'test').nhl_lines([EVENT]) == 1
    row=dict(c.execute('SELECT * FROM lineup_snapshot').fetchone())
    assert (row['event_id'],row['status'],row['player']) == ('master-1','unknown','Active Skater')
    assert c.execute('SELECT count(*) FROM raw_blob').fetchone()[0] == 2
    c.close()


def test_nhl_ambiguous_match_skips_gamecenter():
    c=connect(':memory:')
    assert Sources(c,FixtureClient(),NOW,'test').nhl_lines([EVENT,dict(EVENT,event_id='other')]) == 0
    assert c.execute('SELECT count(*) FROM raw_blob').fetchone()[0] == 1
    c.close()


@pytest.mark.skipif(os.environ.get('W1_NHL_LIVE') != '1',reason='opt-in live dry call')
def test_live_dry_call():
    """No production writes: use current master identities and memory receipts."""
    import sqlite3
    from pathlib import Path
    from recorder.http import Client
    from recorder.storage import ROOT
    now=datetime.now(timezone.utc)
    master=Path(os.environ.get('MB_DATA_DIR',ROOT/'data'))/'master.db'
    with sqlite3.connect(f'file:{master}?mode=ro',uri=True) as db:
        db.row_factory=sqlite3.Row
        events=[dict(r) for r in db.execute("SELECT * FROM events WHERE league='nhl'")
                if now.isoformat() < r['start_utc']][:30]
    c=connect(':memory:')
    source=Sources(c,Client(),now,'live-dry')
    errors=[]
    for method in (source.nhl_lines,source.nhl_published_lines):
        try:method(events)
        except Exception as exc:errors.append(f'{type(exc).__name__}: {exc}')
    print('NHL live dry:',[tuple(r) for r in c.execute('SELECT status,count(*) FROM lineup_snapshot GROUP BY status')],errors)
    c.close()


def test_goalie_confirmation_does_not_confirm_skater_lines():
    rows=published_lines(html('confirmed').replace('Confirmed Lines','Confirmed Goalie'),[EVENT],NOW,NOW.isoformat())
    assert rows[0]['status']=='projected'


FIXTURE = Path(__file__).resolve().parents[1] / 'research/loop_runs/confident_picks_wave9_2026-10-28/nhl_lineups_sample.html'


def test_saved_rotowire_fixture_matches_phi_wsh():
    body = FIXTURE.read_text()
    event = dict(EVENT, event_id='phi-wsh', away='Philadelphia Flyers',
                 home='Washington Capitals', away_abbr='PHI', home_abbr='WSH',
                 start_utc='2026-10-28T23:30:00Z')
    rows = published_lines(body, [event], NOW, NOW.isoformat())
    assert len(rows) == 20
    assert {r['event_id'] for r in rows} == {'phi-wsh'}
    assert {r['status'] for r in rows} == {'projected'}
    assert {r['starter'] for r in rows} == {1}
    assert {r['team'] for r in rows} == {'Philadelphia Flyers', 'Washington Capitals'}
    assert any(r['player'] == 'Alex Ovechkin' and r['team'] == 'Washington Capitals' for r in rows)
    assert any(r['player'] == 'Denver Barkey' and r['team'] == 'Philadelphia Flyers' for r in rows)
    assert not {r['player'] for r in rows} & {'Logan Thompson', 'Joseph Woll', 'Nikita Grebenkin', 'Vincent Desharnais'}


@pytest.mark.parametrize('label', ['IR', 'IR-LT', 'Out', 'Questionable', ''])
def test_injury_labels_are_not_scratches(label):
    body = html().replace('Healthy Scratch', label)
    assert [r['player'] for r in published_lines(body, [EVENT], NOW, NOW.isoformat())] == ['Active Skater']


@pytest.mark.parametrize('label', ['Scratch', 'Scratched', 'Healthy Scratch'])
def test_explicit_scratch_and_conflicting_evidence(label):
    body = html().replace('Healthy Scratch', label)
    rows = published_lines(body, [EVENT], NOW, NOW.isoformat())
    assert rows[-1]['starter'] == 0
    body = body.replace('title="Scratch"', 'title="Active Skater"')
    assert published_lines(body, [EVENT], NOW, NOW.isoformat()) == []


def test_saved_fixture_requires_selected_today_for_receipt_date():
    body = FIXTURE.read_text().replace('filter-link is-selected', 'filter-link')
    assert published_lines(body, [EVENT], NOW, NOW.isoformat()) == []


def test_empty_database_published_capture_is_durable_and_deduplicated(tmp_path):
    """First NHL inserts survive close, without waiting for a source-wide commit."""
    class Client:
        def get(self, url):
            if 'rotowire.com' not in url:
                raise RuntimeError('fixture only supplies RotoWire')
            return html('confirmed').encode()
    filename = tmp_path / 'snapshots.db'
    c = connect(filename)
    source = Sources(c, Client(), NOW, 'T-3m')
    assert source.nhl_published_lines([EVENT]) == 2
    assert source.nhl_published_lines([EVENT]) == 0
    assert not c.in_transaction
    c.close()
    c = connect(filename)
    assert [tuple(r) for r in c.execute(
        'SELECT status,starter,count(*) FROM lineup_snapshot GROUP BY status,starter ORDER BY starter'
    )] == [('confirmed', 0, 1), ('confirmed', 1, 1)]
    assert c.execute('SELECT count(*) FROM raw_blob').fetchone()[0] == 1
    c.close()


def test_snapshot_insert_and_duplicate_release_writer_lock(tmp_path):
    from recorder.storage import insert
    filename = tmp_path / 'snapshots.db'
    first = connect(filename)
    second = connect(filename)
    second.execute('PRAGMA busy_timeout=0')
    row = dict(source='fixture', league='nhl', event_id='g', team='Home',
               player='Skater', starter=1, status='confirmed',
               fetched_at=NOW.isoformat(), slot='T-3m')
    assert insert(first, 'lineup_snapshot', **row) == 1
    assert insert(first, 'lineup_snapshot', **row) == 0
    assert not first.in_transaction
    assert insert(second, 'lineup_snapshot', **dict(row, player='Other')) == 1
    # Explicit transactions still preserve callers' rollback boundary.
    first.execute('BEGIN IMMEDIATE')
    insert(first, 'lineup_snapshot', **dict(row, player='Rolled Back'))
    first.rollback()
    assert second.execute('SELECT count(*) FROM lineup_snapshot').fetchone()[0] == 2
    first.close()
    second.close()


def test_saved_fixture_matches_all_tonight_identities_with_njd_alias():
    games = [('PHI', 'WSH', '23:30', '2026-10-28'),
             ('CGY', 'EDM', '00:30', '2026-10-29'),
             ('NJ', 'COL', '01:00', '2026-10-29'),
             ('TOR', 'SEA', '02:00', '2026-10-29')]
    events = [dict(EVENT, event_id=str(i), away_abbr=away, home_abbr=home,
                   start_utc=f'{day}T{clock}:00Z')
              for i, (away, home, clock, day) in enumerate(games)]
    rows = published_lines(FIXTURE.read_text(), events, NOW, NOW.isoformat())
    assert {r['event_id'] for r in rows} == {'0', '1', '2', '3'}
    assert {r['status'] for r in rows} == {'projected'}


def test_goalie_only_confirmation_stays_projected_after_insert():
    class Client:
        def get(self, url):
            return html('confirmed').replace('Confirmed Lines', 'Confirmed Goalie').encode()
    c = connect(':memory:')
    assert Sources(c, Client(), NOW, 'T-3m').nhl_published_lines([EVENT]) == 2
    assert tuple(c.execute("SELECT status,starter FROM lineup_snapshot WHERE player='Active Skater'").fetchone()) == ('projected', 1)
    c.close()


@pytest.mark.parametrize('marker', [
    '<div data-source="team" class="is-confirmed lineup__status"><span>Confirmed</span> Lines</div>',
    "<div class='lineup__status is-confirmed'><b>Lineup</b>&nbsp;Confirmed</div>",
    '<div class="lineup__status is-confirmed extra">Confirmed <strong>Lines</strong></div>',
])
def test_nested_explicit_skater_status(marker):
    body = html('confirmed').replace('<div class="lineup__status is-confirmed">Confirmed Lines</div>', marker)
    rows = published_lines(body, [EVENT], NOW, NOW.isoformat())
    assert rows[0]['status'] == 'confirmed'
    assert rows[0]['starter'] == 1


@pytest.mark.parametrize('marker', [
    '<div class="lineup__status is-unconfirmed">Confirmed Lines</div>',
    '<div class="lineup__status is-confirmed is-expected">Confirmed Lines</div>',
    '<div class="lineup__status is-confirmed">Confirmed Lines</div><div class="lineup__status is-expected">Expected Lines</div>',
    '<div class="lineup__status is-confirmed"><script>Confirmed Lines</script></div>',
    '<div class="lineup__status is-confirmed">Confirmed</div>',
    '<div class="lineup__status is-confirmed">Confirmed Lines pending</div>',
    '<div class="lineup__status is-confirmed"><b>Confirmed Lines</div>',
])
def test_ambiguous_skater_status_fails_closed(marker):
    body = html('confirmed').replace('<div class="lineup__status is-confirmed">Confirmed Lines</div>', marker)
    assert published_lines(body, [EVENT], NOW, NOW.isoformat())[0]['status'] == 'projected'


def test_confirmation_is_team_scoped_and_goalie_row_cannot_authorize():
    body = html('confirmed')
    away = '''<ul class="lineup__list is-visit">
    <li><div class="lineup__pos">G</div><div class="lineup__status is-confirmed">Confirmed Lines</div></li>
    <li><div class="lineup__pos">C</div><a title="Away Skater" href="/hockey/player/away-1">A</a></li></ul>'''
    body = body.replace('<ul class="lineup__list is-home">', away + '<ul class="lineup__list is-home">')
    rows = published_lines(body, [EVENT], NOW, NOW.isoformat())
    assert [(r['player'], r['status']) for r in rows if r['starter']] == [
        ('Away Skater', 'projected'), ('Active Skater', 'confirmed')]


def test_confirmed_saved_fixture_promotes_only_named_team_skaters():
    body = FIXTURE.read_text()
    # Synthetic positive control derived from the saved receipt, not live evidence.
    body = body.replace('<ul class="lineup__list is-home">',
                        '<ul class="lineup__list is-home"><li><div class="is-confirmed lineup__status"><b>Confirmed</b> Lines</div></li>', 1)
    event = dict(EVENT, event_id='phi-wsh', away='Philadelphia Flyers',
                 home='Washington Capitals', away_abbr='PHI', home_abbr='WSH',
                 start_utc='2026-10-28T23:30:00Z')
    class Client:
        def get(self, url):
            return body.encode()
    c = connect(':memory:')
    assert Sources(c, Client(), NOW, 'T-3m').nhl_published_lines([event]) == 20
    assert [tuple(r) for r in c.execute(
        'SELECT team,status,starter,count(*) FROM lineup_snapshot GROUP BY 1,2,3 ORDER BY team'
    )] == [('Philadelphia Flyers', 'projected', 1, 10), ('Washington Capitals', 'confirmed', 1, 10)]
    c.close()


def test_status_markup_watch_reports_nested_labels_without_authorizing_skaters():
    from recorder.nhl_lines import status_markup
    body = html('confirmed').replace('Confirmed Lines', '<b>Confirmed</b> Goalie')
    assert status_markup(body) == [dict(
        classes=['is-confirmed', 'lineup__status'], label='Confirmed Goalie')]
    assert published_lines(body, [EVENT], NOW, NOW.isoformat())[0]['status'] == 'projected'


def test_wave10_status_markup_watch_baseline():
    from recorder.nhl_lines import status_markup
    fixture = FIXTURE.parent.parent / 'confident_picks_wave10_2026-10-28/nhl_lineups_live.html'
    labels = status_markup(fixture.read_text())
    assert [row['label'] for row in labels].count('Confirmed') == 5
    assert [row['label'] for row in labels].count('Expected') == 3
    assert len(labels) == 8
    assert not any('Lines' in row['label'] or 'Lineup' in row['label'] for row in labels)
    assert status_markup(fixture.read_text()) == status_markup(FIXTURE.read_text())


SCOPED_FIXTURE = Path(__file__).parent / 'fixtures/nhl_lines/scoped_skaters.html'


def test_saved_scoped_forward_and_defense_confirmation():
    body = SCOPED_FIXTURE.read_text()
    rows = published_lines(body, [EVENT], NOW, NOW.isoformat())
    assert [(r['player'], r['status']) for r in rows] == [
        ('Center One', 'confirmed'), ('Defense One', 'projected'), ('Away One', 'projected')]
    body = body.replace('is-projected">Projected Defense Pairings',
                        'is-confirmed">Defense Pairings Confirmed')
    rows = published_lines(body, [EVENT], NOW, NOW.isoformat())
    assert [(r['player'], r['status']) for r in rows] == [
        ('Center One', 'confirmed'), ('Defense One', 'confirmed'), ('Away One', 'projected')]


def test_scoped_projection_vetoes_global_confirmation():
    body = SCOPED_FIXTURE.read_text().replace(
        '<li class="lineup__title">FORWARDS</li>',
        '<li><div class="lineup__status is-confirmed">Confirmed Lines</div></li>'
        '<li class="lineup__title">FORWARDS</li>', 1)
    rows = published_lines(body, [EVENT], NOW, NOW.isoformat())
    assert [(r['player'], r['status']) for r in rows][:2] == [
        ('Center One', 'confirmed'), ('Defense One', 'projected')]


@pytest.mark.parametrize('marker', [
    '<div class="lineup__status is-confirmed">Confirmed Forward Lines pending</div>',
    '<div class="lineup__status is-confirmed is-projected">Confirmed Forward Lines</div>',
    '<div class="lineup__status is-confirmed">Confirmed Goalie</div>',
    '<div class="lineup__status is-confirmed">Confirmed</div>',
])
def test_scoped_uncertain_labels_never_confirm(marker):
    body = SCOPED_FIXTURE.read_text().replace(
        '<div class="lineup__status is-confirmed"><b>Confirmed</b> Forward Lines</div>', marker)
    assert {r['status'] for r in published_lines(body, [EVENT], NOW, NOW.isoformat())} == {'projected'}


def test_player_row_status_cannot_confirm_team():
    body = html('confirmed').replace(
        '<li><div class="lineup__status is-confirmed">Confirmed Lines</div></li>', '')
    body = body.replace('<a title="Active Skater"',
                        '<div class="lineup__status is-confirmed">Confirmed Lines</div><a title="Active Skater"')
    assert published_lines(body, [EVENT], NOW, NOW.isoformat())[0]['status'] == 'projected'


def test_saved_scoped_source_inserts_only_explicit_confirmations():
    class Client:
        def get(self, url):
            if 'rotowire.com' not in url:
                raise RuntimeError('offline fixture only')
            return SCOPED_FIXTURE.read_bytes()
    c = connect(':memory:')
    assert Sources(c, Client(), NOW, 'fixture').nhl_published_lines([EVENT]) == 3
    assert [tuple(r) for r in c.execute(
        'SELECT player,status FROM lineup_snapshot ORDER BY player'
    )] == [('Away One', 'projected'), ('Center One', 'confirmed'), ('Defense One', 'projected')]
    c.close()


def test_generic_confirmation_in_forward_section_cannot_confirm_defense():
    body = SCOPED_FIXTURE.read_text().replace('<b>Confirmed</b> Forward Lines', 'Confirmed Lines')
    body = body.replace('<div class="lineup__status is-projected">Projected Defense Pairings</div>', '')
    rows = published_lines(body, [EVENT], NOW, NOW.isoformat())
    assert [(r['player'], r['status']) for r in rows][:2] == [
        ('Center One', 'confirmed'), ('Defense One', 'projected')]


TONIGHT_FIXTURE = Path(__file__).parent / 'fixtures/nhl_lines/rotowire_2026-10-28.html'


@pytest.mark.parametrize('explicit_lines', [False, True])
def test_wave20_tonight_confirmed_in_counts_only_explicit_skater_lines(explicit_lines):
    """Replay the live receipt; the positive control is synthetic, team scoped."""
    import hashlib
    from recorder.nhl_lines import status_markup
    from scripts.nhl_neartip_capture import counts

    receipt = json.loads(TONIGHT_FIXTURE.with_suffix('.json').read_text())
    raw = TONIGHT_FIXTURE.read_bytes()
    assert receipt['robots_allowed'] is True
    assert hashlib.sha256(raw).hexdigest() == receipt['sha256']
    body = raw.decode()
    labels = status_markup(body)
    assert [r['label'] for r in labels].count('Confirmed') == 7
    assert [r['label'] for r in labels].count('Expected') == 1
    games = [
        ('PHI', 'WSH', '2026-10-28T23:30:00Z'),
        ('CGY', 'EDM', '2026-10-29T00:30:00Z'),
        ('NJ', 'COL', '2026-10-29T01:00:00Z'),
        ('TOR', 'SEA', '2026-10-29T02:00:00Z'),
    ]
    events = [dict(EVENT, event_id=f'tonight-{i}', away=away, home=home,
                   away_abbr=away, home_abbr=home, start_utc=start)
              for i, (away, home, start) in enumerate(games)]
    if explicit_lines:
        body = body.replace(
            '<ul class="lineup__list is-home">',
            '<ul class="lineup__list is-home"><li><div class="lineup__status is-confirmed">'
            'Confirmed Lines</div></li>', 1)

    class SavedClient:
        fetched_at = {receipt['url']: receipt['fetched_at']}

        def get(self, url):
            if url != receipt['url']:
                raise RuntimeError('offline RotoWire replay only')
            return body.encode()

    now = datetime.fromisoformat(receipt['fetched_at'])
    expected = published_lines(body, events, now, receipt['fetched_at'])
    assert len(expected) == 80
    assert {r['event_id'] for r in expected} == {e['event_id'] for e in events}
    with connect(':memory:') as conn:
        source = Sources(conn, SavedClient(), now, 'wave20-dry-run')
        assert source.nhl_published_lines(events) == 80
        grouped = counts(conn, [e['event_id'] for e in events])
        confirmed_in = sum(r[3] for r in grouped if r[1] == 'confirmed' and r[2] == 1)
        assert confirmed_in == (10 if explicit_lines else 0)
        assert sum(r[3] for r in grouped if r[1] == 'projected') == (70 if explicit_lines else 80)
        confirmed = conn.execute(
            "SELECT DISTINCT event_id,team FROM lineup_snapshot WHERE status='confirmed' AND starter=1"
        ).fetchall()
        assert [tuple(r) for r in confirmed] == ([('tonight-0', 'WSH')] if explicit_lines else [])
        assert conn.execute('SELECT count(*) FROM raw_blob').fetchone()[0] == 1
        assert source.nhl_published_lines(events) == 0
