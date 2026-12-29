from scripts.capture_gap_load import asof, instant
import pytest


def row(at='2026-10-31T00:50:00Z', **kw):
    return dict(source='test', sport='nba',event_id='1',player='P',market='points',side='under',variant='base',line=5.5,fetched_at=at,start_utc='2026-10-31T01:00:00Z',**kw)


def test_strict_cutoffs_and_close():
    rows=[row(),row('2026-10-31T01:00:00Z'),row('2026-10-31T00:40:00Z')]
    assert asof(rows,'2026-10-31T00:50:00Z')[0]['fetched_at'].endswith('40:00Z')
    assert len(asof(rows,'2026-10-31T01:30:00Z',closing=True))==1
    assert asof([rows[2]],'2026-10-31T01:30:00Z',closing=True)==[]


def test_new_strike_supersedes_old_but_keeps_contemporaneous_alts():
    newer=row('2026-10-31T00:55:00Z');newer['line']=6.5
    alternate=dict(newer,line=7.5)
    out=asof([row(),newer,alternate,newer],'2026-10-31T01:00:00Z')
    assert {r['line'] for r in out}=={6.5,7.5}
    assert len(out)==2


def test_unknown_start_postgame_and_explicit_withdrawal():
    old=row();bad=dict(old,start_utc=None)
    assert asof([bad,dict(old,pregame=False)],'2026-10-31T01:00:00Z')==[]
    assert asof([old,dict(row('2026-10-31T00:55:00Z'),available=False)],'2026-10-31T01:00:00Z')==[]


def test_requires_timezone_and_normalizes_offsets():
    with pytest.raises(ValueError):instant('2026-10-31T00:00:00')
    with pytest.raises(ValueError):asof([],'2026-10-31T00:00:00')
    assert instant('2026-10-30T18:00:00-07:00')==instant('2026-10-31T01:00:00Z')


def test_game_lines_loader_excludes_retrospective_and_filters_close(tmp_path):
    import sqlite3,json
    from scripts.capture_gap_load import load_game_lines
    p=tmp_path/'own.sqlite3'
    with sqlite3.connect(p) as c:
        c.execute('CREATE TABLE game_lines(closing_status,notes,book_or_source,sport,event_key,market,line,fetched_at,home_price,away_price,over_price,under_price)')
        values=('observed_pregame',json.dumps({'start_utc':'2026-10-31T01:00:00Z'}),'book','NFL','game','total',45.5,'2026-10-31T00:55:00Z',None,None,-110,-110)
        c.execute('INSERT INTO game_lines VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',values)
        c.execute('INSERT INTO game_lines VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',('retrospective_close_timing_unverified',)+values[1:])
    out=load_game_lines(p,'2026-10-31T01:00:00Z',closing=True)
    assert len(out)==2
    assert {r['side'] for r in out}=={'over','under'}
    assert load_game_lines(p,'2026-10-31T00:55:00Z')==[]


def test_injury_join_preserves_actual_availability():
    from scripts.capture_gap_load import join_event
    injury=dict(row(),start_utc=None,team='Home',event_id=None)
    events=[dict(sport='nba',event_id='native',home='Home',away='Away',start_utc='2026-10-31T01:00:00Z')]
    out=join_event([injury],events)
    assert out[0]['event_id']=='native'
    assert out[0]['fetched_at']==injury['fetched_at']
    assert join_event([dict(injury,team='Unmatched')],events)==[]


def test_football_capture_preserves_real_lines_and_receipt(monkeypatch):
    from scripts import capture_gap_loop as mod
    from datetime import datetime,timezone
    monkeypatch.setattr(mod,'now',lambda:datetime(2026,10,31,0,0,tzinfo=timezone.utc))
    capture=mod.Capture.__new__(mod.Capture)
    capture.football_events=[];capture.state={};saved=[]
    event={'id':'native','date':'2026-11-01T18:00:00Z','competitions':[{'status':{'type':{'state':'pre'}},'competitors':[{'homeAway':side,'team':{'id':str(i),'displayName':side,'abbreviation':side}} for i,side in enumerate(('home','away'))],'odds':[{'provider':{'name':'real'},'overUnder':45.5,'overOdds':-110,'underOdds':-110}]}]}
    rec={'fetched_at':'2026-10-31T00:00:00Z','fetched_at_pt':'2026-10-30T17:00:00-07:00','sha256':'actual-receipt'}
    capture.get=lambda url,source:({'events':[event]} if '/scoreboard?' in url else {'header':{'competitions':[{'status':{'type':{'state':'pre'}}}]}},rec)
    def emit(source,rows):saved.extend(rows);return len(rows)
    capture.emit=emit
    report=capture.football()
    lines=[r for r in saved if r['market']=='total']
    assert lines and all(r['line']==45.5 and r['receipt_sha256']=='actual-receipt' for r in lines)
    assert all(r.get('confirmed_inactives') is False for r in saved if r['market']=='pregame_summary')
    assert report['rows']==len(saved)


def test_optional_age_limit_rejects_stale_last_observation():
    assert asof([row()],'2026-10-31T00:59:00Z',max_age_seconds=300)==[]


def test_tomorrow_nhl_page_keeps_pp_scope_separate_from_goalie_confirmation(monkeypatch):
    from scripts import capture_gap_loop as mod
    class DB:
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def execute(self,*a):return self
        def fetchone(self):return None
    monkeypatch.setattr(mod,'ro',lambda p:DB())
    c=mod.Capture.__new__(mod.Capture)
    c.events=[dict(event_id='game',league='nhl',home='Home',away='Away',home_abbr='BOS',away_abbr='CHI',start_utc='2026-10-31T17:00:00Z')]
    header='<a class="filter-link is-selected" href="/hockey/nhl-lineups.php?date=tomorrow" data-val="Tomorrow">Tomorrow</a>'
    game='<div class="lineup is-nhl"><div class="lineup__time">1:00 PM ET</div><div class="lineup__abbr">CHI</div><div class="lineup__abbr">BOS</div>'
    for side,player in [('visit','Away Skater'),('home','Home Skater')]:
        game+=f'<ul class="lineup__list is-{side}"><li class="lineup__player-highlight"><a href="/hockey/player/goalie-1">Named Goalie</a><div class="is-confirmed">Confirmed</div></li><li class="lineup__title">POWER PLAY #1</li><li><div class="lineup__pos">C</div><a title="{player}" href="/hockey/player/skater-1">{player}</a></li></ul>'
    rec=dict(fetched_at='2026-10-31T01:00:00Z',sha256='real')
    c.get=lambda url,source,**kw:(header+game if '?date=tomorrow' in url else '',rec)
    saved=[]
    c.emit=lambda source,rows:(saved.extend(rows) or len(rows))
    report=c.nhl_roles()
    assert report['pp_rows']==2 and report['games']==1
    assert all(r['status']=='projected' for r in saved if r['market']=='published_role')
    assert all(r['status']=='confirmed' for r in saved if r['market']=='starting_goalie')
