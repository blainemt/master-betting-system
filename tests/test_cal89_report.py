import sqlite3

import pytest

from scripts.cal89_report import backtest, joint, stats, tables
from research.cal89.refresh import contracts


def leg(**kw):
    return dict(dict(p=.94, ask=.82, y=1, source='test', source_id=1,
                     date='2026-10-21', captured_at='2026-10-21T18:00:00+00:00',
                     start_utc='2026-10-21T23:00:00+00:00', event_id='a', market='ML'), **kw)


def test_empty_and_bucket_boundaries():
    assert stats([])['wilson95'] is None
    b=tables([leg(p=.889),leg(p=.89),leg(p=1,y=0)])
    assert b['>=89']['n']==2
    assert b['>=89']['hit_rate']==.5
    assert b['95-100']['n']==1
    assert stats([leg()])['wilson95'][0]==pytest.approx(.20654,abs=1e-5)


def test_joint_missing_role_price_and_gap_fail_closed():
    assert joint(leg())
    assert not joint(leg(player='A'))
    assert joint(leg(player='A',starter=True))
    assert not joint(leg(ask=None))
    assert not joint(leg(ask=.7))
    assert not joint(leg(ask=.91))


def test_replay_uses_full_rules_and_real_binary_outcomes():
    rows=[leg(),leg(source_id=2,event_id='b',y=0)]
    b=backtest(rows)
    two=next(r for r in b['nights'] if r['legs']==2)
    assert two['n']==1 and two['wins']==0
    assert two['independent_estimate']==pytest.approx(.94**2)
    assert backtest([leg(player='missing'),rows[1]])['n_tickets']==0
    assert backtest([leg(captured_at='2026-10-22T00:00:00+00:00'),rows[1]])['n_tickets']==0


def test_contract_parser_earliest_capture_not_first_threshold_crossing():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE events(event_id TEXT,start_utc TEXT)')
    c.execute('CREATE TABLE pick_log(id INTEGER,shown_at TEXT,start_utc TEXT,flags TEXT,league TEXT,event_id TEXT,player TEXT,market TEXT,selection TEXT,line REAL,result TEXT,model_prob REAL,venue TEXT,venue_implied REAL)')
    c.execute("INSERT INTO events VALUES('a','2026-10-21T23:00:00Z')")
    for i,p,res in [(1,.7,None),(2,.99,'win')]:
        c.execute("INSERT INTO pick_log VALUES(?,? ,NULL,NULL,'nba','a',NULL,'ML','home',NULL,?,?,'Kalshi',.8)",(i,f'2026-10-21T1{i}:00:00Z',res,p))
    rs,conflicts=contracts(c)
    assert conflicts==0 and len(rs)==1
    assert rs[0]['model_p']==.7 and rs[0]['y']==1
    c.execute("UPDATE pick_log SET result='loss' WHERE id=1")
    assert contracts(c)==([],1)


def test_live_replay_local_finals_without_invented_grades(tmp_path, monkeypatch):
    import json
    import scripts.cal89_report as report
    folder=tmp_path/'data/live_snipe';folder.mkdir(parents=True)
    finals={g:dict(_score={'AAA':100,'BBB':90},_home='BBB',_players={}) for g in ('a','b')}
    (folder/'finals_2026-10-21.json').write_text(json.dumps(finals))
    rows=[dict(kind='game_line',stat='KXNBAGAME',strike=0,game=g,ticker=f'X-EVT-{team}',
               ask=.82,bid=.9,est=.94,scan_ts=1,period=2,margin=0) for g,team in [('a','AAA'),('b','BBB')]]
    rows.append(dict(rows[0],game='unknown',ticker='X-EVT-UNKNOWN'))
    (folder/'scans_2026-10-21.jsonl').write_text('\n'.join(json.dumps(r) for r in rows))
    monkeypatch.setattr(report,'ROOT',tmp_path)
    result=report.live_replay()['by_size']['2']
    assert result['n']==1 and result['wins']==0
    assert result['independent_estimate']==pytest.approx(.94**2)
