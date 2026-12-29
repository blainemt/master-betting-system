"""Synthetic frozen opportunity/pricing checks; never use live writes or network."""
import json
from datetime import date, timedelta
from unittest.mock import Mock

import pytest
from engine import opportunity as opp
from engine import news_opp as news

NOW = '2026-10-21T18:02:00+00:00'
CUT = '2026-10-21T18:00:00+00:00'
PRE = '2026-10-21T17:59:00+00:00'


def boxes(start='2024-01-01', games=5):
    rows = []
    for i in range(games):
        for pid, pos in [('a', 'G'), ('g', 'G'), ('f', 'F'), ('c', 'C')]:
            rows.append(dict(date=str(date.fromisoformat(start)+timedelta(days=i)), gid=str(i), team='A', pid=pid, name=pid, position=pos, minutes=20., points=20., rebounds=5., assists=5., threes=2.))
    return rows


def test_allocation_conserves_minutes_and_cap():
    players = opp.prior(boxes(), '2024-01-06')
    allocated = opp.allocations(players, ['a'])
    assert sum(allocated.values()) == pytest.approx(20.)
    assert allocated == pytest.approx({'g': 10., 'f': 5., 'c': 5.})
    for p in players:
        if p['pid'] == 'g':
            p['minutes'] = 41.
    assert opp.allocations(players, ['a'])['g'] == 1.


def test_beta_recovers_planted_and_excludes_holdout(tmp_path):
    rows = boxes(); planted = {'G': .4, 'F': .6, 'C': .8}
    for p, pos, allocation in [('g', 'G', 10.), ('f', 'F', 5.), ('c', 'C', 5.)]:
        rows.append(dict(rows[0], date='2024-01-06', gid='absence', pid=p, name=p, position=pos, minutes=20+planted[pos]*allocation))
    rows += [dict(r, date='2025-10-21', minutes=2000) for r in rows[-3:]]
    result = opp.fit_beta(rows, tmp_path/'beta.json')
    assert result['beta'] == pytest.approx(planted)
    assert result['date_range'] == ['2024-01-06', '2024-01-06']
    assert result['n'] == {'G': 1, 'F': 1, 'C': 1}


def test_p1_direction_and_eb_prior_only():
    assert news.updated_probability(20.5, .5, 2., 10.) > .5
    assert news.updated_probability(20.5, .5, -2., 10.) < .5
    h = boxes()
    h.append(dict(h[0], date='2024-01-06', points=999999))
    p = opp.project(h, ['a'], '2024-01-06', {'G': 1., 'F': 1., 'C': 1.})['g']
    assert p['rate']['points'] == pytest.approx(1.)
    assert p['delta']['points'] == pytest.approx(10.)


def quote(book='Dabble', **kw):
    return dict(dict(id=1, source=book, book=book, league='nba', event_id='e', player='g', market='player_points', selection='over', line=20.5, price=100, fetched_at=PRE), **kw)


def test_stale_quote_rejects_changed_recapture():
    pre = quote()
    post = quote(price=-120, fetched_at='2026-10-21T18:01:00+00:00')
    assert news.stale_quote([pre, post], CUT, NOW) is None
    assert news.stale_quote([post], CUT, NOW) is None
    assert news.stale_quote([dict(pre, fetched_at=CUT)], CUT, NOW) is None
    assert news.stale_quote([pre], CUT, NOW) == pre
    # Unchanged recaptures are explicitly allowed by 'no changed capture since'.
    assert news.stale_quote([pre, dict(pre, fetched_at=CUT)], CUT, NOW) == pre


def fixture(monkeypatch, tmp_path, start='2026-10-21T19:00:00+00:00'):
    event = dict(id=1, league='nba', event_id='e', home='Alpha', home_abbr='A', away='Beta', away_abbr='B', fetched_at=PRE, start_utc=start)
    trigger = dict(id=7, sport='nba', event_id='e', team='Alpha', player='a', kind='injury_status', new_status='out', first_seen_at=CUT)
    data = dict(news_event=[trigger], event_snapshot=[event], injury_snapshot=[], kalshi_ladder_snapshot=[], line_snapshot=[quote(), quote('Pinnacle', price=-110), quote('Pinnacle', selection='under', price=-110)])
    monkeypatch.setattr(news, '_read', lambda: data)
    monkeypatch.setattr(news, '_old_rows', lambda: [])
    monkeypatch.setattr(opp, 'load_beta', lambda: {'G': 1., 'F': 1., 'C': 1.})
    monkeypatch.setattr(news.vacated, 'raw', lambda lg: boxes('2026-10-15'))
    monkeypatch.setattr(news, 'artifact', lambda: {'parameters': {'nba|PROP:player_points|20:30': {'dispersion': 10.}}})
    art = tmp_path/'beta.json'; art.write_text(json.dumps({'sha256': 'test'}))
    monkeypatch.setattr(opp, 'ARTIFACT', art)
    return data


def test_dry_run_never_writes(monkeypatch, tmp_path):
    fixture(monkeypatch, tmp_path)
    import edge_log
    writer = Mock(side_effect=AssertionError('write attempted'))
    monkeypatch.setattr(edge_log, 'log_legs', writer)
    monkeypatch.setattr(news, 'freeze', writer)
    report = news.scan(NOW, dry_run=True)
    assert report['candidate_count'] == 1
    leg = report['candidates'][0]
    assert leg['p']-leg['p_market'] >= .03
    assert 'paper:news_opp' in leg['flags']
    assert 'news_event:7' in leg['flags']
    assert report['frozen'] == 0
    writer.assert_not_called()


def test_started_events_rejected(monkeypatch, tmp_path):
    fixture(monkeypatch, tmp_path, start=NOW)
    writer = Mock(side_effect=AssertionError('write attempted'))
    monkeypatch.setattr(news, 'freeze', writer)
    report = news.scan(NOW, dry_run=True)
    assert report['candidate_count'] == 0
    assert report['skipped']['started_or_within_3m'] == 1
    writer.assert_not_called()


def test_anchor_requires_coherent_pair_and_strict_pre_news():
    pin = [quote('Pinnacle', price=-110), quote('Pinnacle', selection='under', price=-110)]
    assert news.anchor(pin, 20.5, CUT)[0] == pytest.approx(.5)
    assert news.anchor([dict(q, fetched_at=CUT) for q in pin], 20.5, CUT) is None
    assert news.anchor(pin[:1], 20.5, CUT) is None
    fallback = [dict(q, book=b) for b in ('FanDuel', 'Bovada') for q in pin]
    assert news.anchor(fallback, 20.5, CUT)[2] == 'FD+BOV'
    assert news.anchor(fallback[:2], 20.5, CUT) is None


def test_survivor_becomes_out_and_dedup(monkeypatch, tmp_path):
    data = fixture(monkeypatch, tmp_path)
    report = news.scan(NOW, dry_run=True)
    monkeypatch.setattr(news, '_old_rows', lambda: report['candidates'])
    assert news.scan(NOW, dry_run=True)['candidate_count'] == 0
    monkeypatch.setattr(news, '_old_rows', lambda: [])
    data['injury_snapshot'].append(dict(id=8, league='nba', team='Alpha', player='g', status='out', fetched_at=NOW))
    assert news.scan(NOW, dry_run=True)['candidate_count'] == 0


def test_frozen_review_requires_30_news_events_and_stop():
    def rows(count, news_count, clv=.1, result='win'):
        return [dict(id=i, shown_at='2026-10-21', flags=[news.TAG, 'news_event:'+str(i % news_count)], event_id='e'+str(i % 20), player=str(i), market='player_points', line=20.5, venue='Dabble', result=result, profit=1. if result == 'win' else -1., prob_clv=clv) for i in range(count)]
    assert not news.review(rows(200, 29))['go']
    assert news.review(rows(200, 30))['go']
    assert not news.review(rows(199, 30))['go']
    assert news.review(rows(100, 30, -.1, 'loss'))['pause_new_entries']
    # Zero CLV counts as a non-win under the frozen >0 rule.
    assert news.review(rows(100, 30, 0., 'loss'))['clv_win_rate'] == 0.


def test_sharp_close_roi_and_survivor_exclusion(tmp_path):
    import sqlite3
    snap = tmp_path/'snapshots.db'
    with sqlite3.connect(snap) as db:
        db.execute('CREATE TABLE news_event(sport, event_id, player, first_seen_at, kind, new_status)')
    leg = dict(league='nba', event_id='e', player='g', market='player_points', selection='over', line=20.5, venue='Dabble', result='win', start_utc='2026-10-21T19:00:00+00:00', flags=[news.TAG, 'news_event:7', json.dumps(dict(venue_break_even=.5, p0=.5, p1=.6))])
    close = [quote('Pinnacle', price=-150), quote('Pinnacle', selection='under', price=130), quote('Bovada', price=400), quote('Bovada', selection='under', price=-600)]
    details = news.settlement(leg, close, snap)
    assert details['reference_source'] == 'Pinnacle'
    assert details['prob_clv'] > 0
    assert details['profit'] == 1.
    with sqlite3.connect(snap) as db:
        db.execute('INSERT INTO news_event VALUES(?,?,?,?,?,?)', ('nba', 'e', 'g', NOW, 'injury_status', 'out'))
    details = news.settlement(leg, close, snap)
    assert details['news_opp_excluded']
    assert details['result'] == 'void'
    assert details['profit'] == 0.
