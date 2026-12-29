"""Alt 50 contract filtering and publication tests, entirely offline."""
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
import alt50 as a
import daily_top50 as d

NOW = datetime(2026, 10, 21, 16, tzinfo=timezone.utc)


def row(ticker='T', **kw):
    return dict(dict(kalshi_ticker=ticker, start_utc=(NOW+timedelta(hours=2)).isoformat(),
                     hit_prob=.8, uncalibrated=False), **kw)


@pytest.mark.parametrize('market,reason', [
    ({'status':'open','yes_ask':1}, None), ({'status':'active','yes_ask':99}, None),
    ({'status':'closed','yes_ask':50}, 'closed'), ({'status':'open'}, 'no valid YES ask'),
    ({'status':'open','yes_ask':0}, 'no valid YES ask'), ({'status':'open','yes_ask':100}, 'no valid YES ask'),
    ({'status':'open','yes_ask_dollars':'0.70'}, None), ({}, 'missing ticker')])
def test_placeable(market, reason):
    assert a.placeable(row(), market, NOW) == reason


def test_started():
    r = row(); r['start_utc'] = NOW.isoformat()
    assert a.placeable(r, {'status':'open','yes_ask':50}, NOW) == 'game started'


def test_sort():
    rows = [row('u', uncalibrated=True), row('c', uncalibrated=False), row('c2', uncalibrated=False)]
    rows[0]['hit_prob'] = .99; rows[2]['hit_prob'] = .9
    assert [r['kalshi_ticker'] for r in a.sort_rows(rows)] == ['c2','c','u']


def test_parlay():
    # Legs must sit within 15c of Model % (pregame market agreement), so use 80c/85c asks.
    result = a.parlay([dict(hit_prob=.94, yes_ask=80, game="a"), dict(hit_prob=.96, yes_ask=85, game="b")])
    assert {k: result[k] for k in ('model', 'price', 'payout')} == pytest.approx(dict(model=.94*.96, price=.68, payout=1/.68))
    assert result['est_quote'] == pytest.approx(.68 * a.parlay_rules.FITTED_MARKUP)
    assert a.parlay([])['payout'] is None


def test_verify_updates_and_drops():
    markets = {'good':dict(status='open', yes_ask=65), 'closed':dict(status='settled', yes_ask=70), 'empty':dict(status='open')}
    fetch = lambda tickers: markets
    rows, counts = a.verify([row(t) for t in ('good','closed','empty','missing')], NOW, fetch)
    assert len(rows) == 1
    assert rows[0]['yes_ask'] == 65
    assert rows[0]['gap'] == pytest.approx(.15)
    assert counts == dict(candidates=4, verified=1, dropped={'closed':1,'no valid YES ask':1,'missing ticker':1})
    with patch.object(a, 'fetch_markets', side_effect=RuntimeError('backoff')):
        assert a.verify([row()], NOW)[0] == []


def test_snapshot_grading_and_calibration(tmp_path):
    import app
    import top_lists
    with patch.object(app, 'DB', str(tmp_path/'master.db')):
        app.init()
        with app.db() as c:
            c.execute("INSERT INTO events(event_id,league,start_utc,home,away,completed,home_score,away_score) VALUES('e','nba',?,'Home','Away',1,100,90)", (NOW.isoformat(),))
            rows = []
            for mk, sel, line, player in [('PROP:player_points','over',24.5,'Player'), ('SPREAD','home',-10.5,None), ('TOTAL','over',190.5,None)]:
                rows.append(dict(event_id='e', league='nba', market=mk, selection=sel, line=line, player=player,
                                 hit_prob=.8, prob_source='model', market_source=None, model_version='test', break_even=.7, venue='Kalshi', market_prob=None, best_price=None, venue_price=.7))
            data = dict(tag=a.tag('all'), kind='alt50', date='2026-10-21', generated_at=NOW.isoformat(), rows=rows, rules={}, excluded={}, considered=3)
            sid, _, _ = d.freeze(c, data)
        with patch('app.box_stat', return_value=25), patch.object(top_lists, 'write_calibration'):
            assert d.grade(app) == 3
        with app.db() as c:
            assert d.grades(c, sid) == {0:'win', 1:'loss', 2:'loss'}
            assert top_lists.model_calibration(c)['legs'] == 3


def test_recorder_mapping_and_build():
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,home,away,home_abbr,away_abbr)')
    c.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?)', ('e','nba',(NOW+timedelta(hours=2)).isoformat(),'Home','Away','H','A'))
    def snap():
        s = sqlite3.connect(':memory:')
        s.execute('CREATE TABLE kalshi_ladder_snapshot(event_id,ticker,series,raw_json,player,fetched_at)')
        for ticker, series, title, player in [('prop','KXNBAPTS','Player: 25+','Player'), ('spread','KXNBASPREAD','Home wins by over 7','')]:
            s.execute('INSERT INTO kalshi_ladder_snapshot VALUES(?,?,?,?,?,?)', ('e',ticker,series,json.dumps(dict(ticker=ticker, yes_sub_title=title, status='open',yes_ask=70)),player,NOW.isoformat()))
        return s
    with patch('daily_top50.candidates', return_value=[]), patch('top_lists.snap_db', side_effect=snap), patch('top_lists.model_prob', return_value=dict(prob=.9,version='test',note='test')), patch('engine.tail_runtime._load', return_value=None):
        data = a.build(c, '2026-10-21', NOW, fetch=lambda ts: {t:dict(status='open',yes_ask=75) for t in ts})
    assert len(data['rows']) == 2
    assert all('UNCALIBRATED' in r['flags'] for r in data['rows'])
    assert next(r for r in data['rows'] if r['market']=='SPREAD')['line'] == -7.5
    assert data['rows'][0]['raw_p'] == .9
    assert 'raw_p' not in a.to_md(data)
    assert data['verification']['verified'] == 2


def test_cli_and_page(tmp_path):
    import io
    import app
    import ui_top50
    data = dict(tag=a.tag('all'), kind='alt50', sport='all', date='2026-10-21', generated_at=NOW.isoformat(),
                as_of='2026-10-21 9:00 AM PT', rows=[], rules={}, excluded={}, considered=0, verification=dict(candidates=0,verified=0,dropped={}))
    with patch.object(app, 'DB', str(tmp_path/'master.db')), patch.object(d, 'ROOT', tmp_path):
        app.init()
        with patch.object(a, 'build', return_value=data), patch.object(d, 'refresh_kalshi', side_effect=AssertionError('unrelated refresh')), patch('sys.stdout', new=io.StringIO()) as out:
            assert d.main(['--list','alt50','--sport','all','--date','2026-10-21']) == 0
        assert 'Verification:' in out.getvalue()
        assert (tmp_path/'data/lists/alt50_all_2026-10-21.md').exists()
        html = ui_top50.view(app, {'list':['alt50'], 'sport':['all'], 'date':['2026-10-21']})
        assert 'same-game legs are correlated' in html
        assert 'raw_p' not in html
        with app.db() as c:
            assert d.snapshots(c, '2026-10-21', a.tag('all'))[0]['n'] == 0


def test_shared_refresh_transport(tmp_path):
    from unittest.mock import MagicMock
    client = MagicMock()
    client.json.side_effect = [dict(markets=[dict(ticker='T0', status='open', yes_ask=42)]), dict(markets=[])]
    with patch('recorder.kalshi_refresh.lock_path', return_value=tmp_path/'refresh.lock'), patch('recorder.kalshi_refresh.backoff_until', return_value=None), patch('recorder.storage.connect') as connect, patch('recorder.http.Client', return_value=client) as cls:
        assert a.fetch_markets(['T'+str(i) for i in range(51)])['T0']['yes_ask'] == 42
        assert client.json.call_count == 2
        assert 'tickers=' in client.json.call_args_list[0].args[0]
        assert cls.call_args.kwargs['backoff'] is connect.return_value
        connect.return_value.close.assert_called_once()


def render_alt50(monkeypatch, rows, selection=()):
    from contextlib import nullcontext
    from types import SimpleNamespace
    import ui_top50
    snap = dict(rows=rows, params={})
    monkeypatch.setattr(d, 'snapshots', lambda *args: [snap])
    app = SimpleNamespace(DB=d.ROOT / 'data/master.db', db=lambda: nullcontext(None), page=lambda title, body, nav: body)
    return ui_top50.alt50_view(app, {'date': ['2026-10-28'], 'leg': list(selection)})


def display_leg(**kw):
    return dict(dict(rank=1, league='nba', who='Team', strike='Win', game='Away @ Home',
                     event_id='a', start_pt='5 PM PT', hit_prob=.95, yes_ask=80,
                     implied=.8, gap=.15, flags=[], kalshi_ticker='T', market='ML'), **kw)


@pytest.mark.parametrize('changes', [
    dict(hit_prob=.88), dict(yes_ask=91), dict(yes_ask=50),
    dict(player='X', starter=False, in_lineup=True),
    dict(player='X', starter=True, in_lineup=True, fouls=4),
    dict(player='X', starter=True, in_lineup=True, blowout_high=True),
])
def test_alt50_calculator_rechecks_submitted_ineligible_legs(monkeypatch, changes):
    html = render_alt50(monkeypatch, [display_leg(**changes)], ['0'])
    assert 'Parlay excluded:' in html
    assert 'Combined Model %:' not in html
    assert '<input disabled' in html


@pytest.mark.parametrize('rows', [
    [display_leg(player='X', starter=True, in_lineup=True, event_id=g) for g in ('a', 'b')],
    [display_leg() for _ in range(3)],
    [display_leg(hit_prob=.9, event_id=str(i)) for i in range(22)],
    [display_leg(hit_prob=.89, yes_ask=90, event_id=g) for g in ('a', 'b')],
])
def test_alt50_calculator_enforces_ticket_rules(monkeypatch, rows):
    html = render_alt50(monkeypatch, rows, map(str, range(len(rows))))
    assert 'Parlay excluded:' in html
    assert 'Combined Model %:' not in html


def test_alt50_calculator_uses_server_rules_and_estimate(monkeypatch):
    html = render_alt50(monkeypatch, [display_leg()], ['0'])
    assert 'Combined Model %: 95.00%' in html
    assert 'Estimated combo quote: 88.05' in html
    assert 'method=get action=/top50' in html
    assert 'legs.reduce' not in html
    assert 'Parlay excluded:' in render_alt50(monkeypatch, [], ['0'])


def test_alt50_empty_state_does_not_build_or_substitute(monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace
    import ui_top50
    monkeypatch.setattr(d, 'snapshots', lambda *args: [])
    monkeypatch.setattr(a, 'build', lambda *args: pytest.fail('must not build on page view'))
    app = SimpleNamespace(DB=d.ROOT / 'data/master.db', db=lambda: nullcontext(None), page=lambda title, body, nav: body)
    assert 'No frozen Alt 50 for 2026-10-28' in ui_top50.alt50_view(app, {'date': ['2026-10-28']})


def test_verify_ranked_cutoff():
    candidates = [row(f'T{i:04}', hit_prob=.99 - i / 10000,
                      uncalibrated=i < 100) for i in range(1766)]
    expected = a.sort_rows(candidates)
    calls = []

    def fetch(tickers):
        calls.append(tickers)
        assert len(calls) <= 3, 'must stop before another request can fail'
        return {t: dict(status='open', yes_ask=65) for t in tickers}

    rows, counts = a.verify(list(reversed(candidates)), NOW, fetch)
    assert calls == [[r['kalshi_ticker'] for r in expected[i:i+50]]
                     for i in range(0, 150, 50)]
    assert rows == [dict(r, yes_ask=65, venue_price=.65, implied=.65,
                         break_even=.65, gap=r['hit_prob']-.65, price_text='65¢')
                    for r in expected[:150]]
    assert counts == dict(candidates=1766, verified=150,
                          dropped={'not verified (below cutoff)': 1616})


def test_verify_continues_until_placeable_target():
    candidates = [row(f'T{i:03}') for i in range(260)]
    calls = []

    def fetch(tickers):
        calls.append(tickers)
        return {t: dict(status='closed' if int(t[1:]) < 60 else 'open', yes_ask=65)
                for t in tickers}

    rows, counts = a.verify(candidates, NOW, fetch)
    assert len(calls) == 4
    assert len(rows) == 140
    assert counts['dropped'] == {'closed': 60, 'not verified (below cutoff)': 60}


@pytest.mark.parametrize('fail_at', [1, 2, 3])
def test_verify_later_failure_discards_partial_success(fail_at):
    calls = []

    def fetch(tickers):
        calls.append(tickers)
        if len(calls) == fail_at:
            raise RuntimeError('HTTP 429')
        return {t: dict(status='open', yes_ask=65) for t in tickers}

    rows, counts = a.verify([row(f'T{i:03}') for i in range(200)], NOW, fetch)
    assert rows == []
    assert counts == dict(candidates=200, verified=0,
                          dropped={'verification unavailable': 200})


def test_verify_exhaustion_empty_and_duplicate_tickers():
    calls = []

    def fetch(tickers):
        calls.append(tickers)
        return {}

    assert a.verify([], NOW, fetch) == ([], dict(candidates=0, verified=0, dropped={}))
    assert calls == []
    rows, counts = a.verify([row(f'T{i:03}') for i in range(51)] + [row('T000')], NOW, fetch)
    assert list(map(len, calls)) == [50, 1]
    assert rows == []
    assert counts == dict(candidates=52, verified=0, dropped={'missing ticker': 52})
