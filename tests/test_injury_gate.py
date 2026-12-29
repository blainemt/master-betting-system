from datetime import datetime, timedelta, timezone
import sqlite3
import pytest
from engine import injury_gate as g

NOW = datetime(2026, 10, 29, 16, tzinfo=timezone.utc)


def evidence(status='Out', age=1, name='Zách Edey Jr.', **extra):
    return g.Evidence([dict(id=1, league='nba', player=name, status=status,
                            fetched_at=(NOW-timedelta(hours=age)).isoformat(), **extra)], NOW)


def leg(name='Zach Edey'):
    return dict(player=name, league='nba', event_id='e', start_utc='2026-10-30T02:00:00+00:00',
                model=.95, yes_ask=.9, flags=[], floor_eligible=True)


@pytest.mark.parametrize('status', ['Out','Doubtful','Inactive','Suspended','IR','Injured Reserve','Reserve/Injured','Out for season','PUP'])
def test_unavailable_removed_even_on_stale_feed(status):
    assert evidence(status, age=80).filter([leg()]) == []


def test_names_team_change_and_explicit_return():
    rows = [dict(id=1,league='nba',player='Zách Edey Jr.',team='Old',status='Out',fetched_at=(NOW-timedelta(hours=2)).isoformat()),
            dict(id=2,league='nba',player='Zach Edey',team='New',status='Available',fetched_at=(NOW-timedelta(hours=1)).isoformat()),
            dict(id=3,league='nba',player='Zach Edey',status='Out',fetched_at=(NOW+timedelta(hours=1)).isoformat())]
    f = g.Evidence(rows,NOW).fields(leg())
    assert f['injury_status']=='Available' and f['injury_soft_ok']


@pytest.mark.parametrize('status', ['Questionable','GTD','Game Time Decision','Unknown'])
def test_tags_displayed_but_never_soft_or_combo(status):
    from scripts.daily_plan import eligible, combo
    ev = evidence(status)
    rows = ev.filter([leg()])
    assert rows and rows[0]['injury_flags']
    assert not eligible(rows[0], NOW)
    assert not ev.filter([leg()],soft=True)
    assert combo(rows,10) is None


def test_missing_stale_and_wrong_slate_fail_closed():
    for ev in (g.Evidence(now=NOW), evidence('Available',age=7), evidence('Available',age=24)):
        row = ev.filter([leg()])[0]
        assert not row['injury_soft_ok'] and row['injury_flags']
        assert not ev.filter([leg()],soft=True)
    assert evidence('Available',age=6).fields(leg())['injury_soft_ok']
    assert not evidence('Available').fields(dict(leg(),start_utc='2026-10-31T02:00:00Z'))['injury_soft_ok']


def test_read_only_loader(tmp_path):
    path = tmp_path/'snapshots.db'
    with sqlite3.connect(path) as c:
        c.execute('create table injury_snapshot(id,league,player,status,fetched_at)')
        c.execute('insert into injury_snapshot values(1,?,?,?,?)',('nba','Zach Edey','Out',NOW.isoformat()))
    assert g.load(NOW,path).filter([leg()])==[]


def test_less_board_drops_out_before_any_other_gate(monkeypatch):
    import unders_list as u
    monkeypatch.setattr(g,'load',lambda *a: evidence())
    monkeypatch.setattr(u,'candidates',lambda *a:[dict(leg(),selection='under',market='PROP:player_rebounds')])
    monkeypatch.setattr(u.tracking,'report',lambda c:dict(qualifies={}))
    assert u.build(None,'2026-10-29',NOW)['rows']==[]


def test_all100_and_alt_drop_out_before_pricing(monkeypatch):
    import top_lists as t
    import alt50
    monkeypatch.setattr(g,'load',lambda *a: evidence())
    monkeypatch.setattr(t.d,'candidates',lambda *a:[leg()])
    monkeypatch.setattr(t,'snap_db',lambda:None)
    monkeypatch.setattr(t,'kalshi_prop_rows',lambda *a:[])
    # All100 must never attempt to model an unavailable player.
    monkeypatch.setattr(t,'model_prob',lambda *a:pytest.fail('modeled OUT'))
    assert t.build(None,'2026-10-29','nba',now=NOW)['rows']==[]
    assert alt50.build(None,'2026-10-29',NOW,pool=[leg()],fetch=lambda _: {})['rows']==[]


def test_plan_drops_out_before_history_lookup(monkeypatch,tmp_path):
    from scripts import daily_plan as p
    master=sqlite3.connect(':memory:');master.row_factory=sqlite3.Row
    master.executescript('create table quotes(event_id,market,selection,line,book,fetched_at,price,league,player);')
    snap=sqlite3.connect(':memory:');snap.row_factory=sqlite3.Row
    snap.executescript("create table kalshi_ladder_snapshot(ticker,league,player,event_id,market,yes_ask); insert into kalshi_ladder_snapshot values('T','nba','Zach Edey','e','PROP:player_rebounds',.9);")
    snap.execute('create table line_snapshot(league,event_id,player,market,selection,line,price,fetched_at,source)')
    # The ordering column is part of real snapshot rows.
    snap.execute('alter table kalshi_ladder_snapshot add column fetched_at')
    monkeypatch.setattr(p,'ro',lambda path: master if path.endswith('master.db') else snap)
    monkeypatch.setattr(p,'slate_events',lambda *a:[dict(event_id='e',league='nba',start_utc=leg()['start_utc'])])
    monkeypatch.setattr(g,'load',lambda *a:evidence())
    monkeypatch.setattr(p.nba,'Runtime',lambda:object())
    monkeypatch.setattr(p.nhl,'Runtime',lambda:object())
    monkeypatch.setattr(p.nfl,'load',lambda *a:([],None))
    assert p.list_a('2026-10-29',NOW)==[]


def test_hyphenated_name_and_ir_designations():
    ev=evidence('Reserve/PUP',name='Nickeil Alexander-Walker Jr.')
    assert not ev.filter([leg('Nickeil Alexander Walker')])
    for status in ('10-day IL','IR-R','Reserve/NFI','Injured'):
        assert g.blocked(status)


def test_current_snapshot_overlay_preserves_grade_index_and_archive(monkeypatch):
    import json
    import daily_top50 as d
    monkeypatch.setattr(g,'load',lambda *a:evidence())
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    d.ensure(c)
    today=datetime.now(d.PT).date().isoformat()
    rows=[leg(),leg('Healthy')]
    for day in (today,'2020-01-01'):
        c.execute('insert into list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) values(?,?,?,?,?,?,?,?)',
                  ('test',day,1,NOW.isoformat(),'sha',2,json.dumps(rows),'{}'))
    current=d.snapshots(c,today,'test')[0]
    assert [r['player'] for r in current['rows']]==['Healthy']
    assert current['rows'][0]['_snapshot_index']==1
    assert len(d.snapshots(c,'2020-01-01','test')[0]['rows'])==2
    assert json.loads(c.execute('select rows_json from list_snapshots where list_date=?',(today,)).fetchone()[0])==rows


def test_top50_pick_log_candidates_drop_out(monkeypatch):
    import daily_top50 as d
    monkeypatch.setattr(g,'load',lambda *a:evidence())
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.executescript('''create table events(event_id,home,away,home_abbr,away_abbr);
        create table pick_log(id,league,event_id,player,market,selection,line,ranking_source,shown_at,start_utc);
        insert into events values('e','Home','Away','H','A');''')
    c.execute('insert into pick_log values(1,?,?,?,?,?,?,?,?,?)',
              ('nba','e','Zach Edey','PROP:player_rebounds','under',4.5,'scheduled_pregame',NOW.isoformat(),leg()['start_utc']))
    assert d.candidates(c,'2026-10-29',NOW)==[]


def test_injury_revision_and_staleness_invalidate_render_cache():
    row=dict(id=1,league='nba',player='A',status='Available',fetched_at=NOW.isoformat())
    a=g.Evidence([row],NOW)
    assert a.cache_key()!=g.Evidence([dict(row,id=2,status='Out')],NOW).cache_key()
    assert a.cache_key()!=g.Evidence([row],NOW+timedelta(hours=6,seconds=1)).cache_key()


def test_partial_updates_do_not_certify_full_slate_and_empty_sweep_can(tmp_path):
    path=tmp_path/'snapshots.db'
    with sqlite3.connect(path) as c:
        c.executescript('create table injury_snapshot(id,league,player,status,fetched_at); create table snapshot_run(league,finished_at,status,event_id,source);')
        c.execute('insert into injury_snapshot values(1,?,?,?,?)',('nba','Other player','Available',NOW.isoformat()))
        c.execute('insert into snapshot_run values(?,?,?,?,?)',('nba',NOW.isoformat(),'ok','','NBA official injury PDF'))
    assert not g.load(NOW,path).fields(leg())['injury_soft_ok']
    with sqlite3.connect(path) as c:
        c.execute('insert into snapshot_run values(?,?,?,?,?)',('nba',NOW.isoformat(),'ok','','injury sweep'))
    assert g.load(NOW,path).fields(leg())['injury_soft_ok']
