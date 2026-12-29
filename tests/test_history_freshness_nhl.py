"""Point-in-time NHL team-history refresh + loud staleness check (2026-11-10)."""
import pytest
from models import history_freshness_nhl as hn
from models.history_freshness import StaleHistoryError

BASE = [dict(sport='nhl', gid='1', date='2026-11-03', season=2026, home='TOR', away='UTA', home_score=2., away_score=3., id_aliases=['1'])]
EV = [('1', '2026-11-04T00:00:00+00:00', 'TOR', 'UTA', 1, 2, 3, '2026-11-04T05:00:00+00:00'),
      ('2', '2026-11-06T00:00:00+00:00', 'TB', 'TOR', 1, 4, 1, '2026-11-06T04:00:00+00:00'),
      ('3', '2026-11-07T00:00:00+00:00', 'NJ', 'LA', 0, None, None, '2026-11-06T20:00:00+00:00')]


def test_aliases_and_as_of_cutoff():
    f = hn.known_finals('2026-11-06T03:00:00+00:00', EV, rec={})
    assert set(f) == {'1'}  # game 2 completion recorded after as_of
    f = hn.known_finals('2026-11-06T05:00:00+00:00', EV, rec={})
    assert f['2']['home'] == 'TBL' and f['2']['start_day'] == '2026-11-05'


def test_refresh_appends_only_and_dedupes():
    f = hn.known_finals('2026-11-06T05:00:00+00:00', EV, rec={})
    h, added = hn.refresh(BASE, None, f)
    assert h[:1] == BASE and [r['gid'] for r in added] == ['2']
    h2, added2 = hn.refresh(h, None, f)
    assert added2 == []


def test_unresolved_started_game_is_stale():
    as_of = '2026-11-07T12:00:00+00:00'
    f = hn.known_finals(as_of, EV, rec={})
    gaps = hn.pending(as_of, f, EV)
    assert set(gaps) == {'3'} and gaps['3']['home'] == 'NJD'
    h, _ = hn.refresh(BASE, as_of, f)
    rep = hn.audit(h, as_of, '2026-11-08', f, gaps)
    assert set(rep['stale_teams']) == {'NJD', 'LAK'}


def test_missing_final_fails_loudly(monkeypatch):
    rep = hn.audit(BASE, '2026-11-06T05:00:00+00:00', '2026-11-06', hn.known_finals('2026-11-06T05:00:00+00:00', EV, rec={}))
    assert set(rep['stale_teams']) == {'TBL', 'TOR'}


def test_live_refresh_is_fresh_and_complete_for_nov10():
    h, rep = hn.fresh_nhl_history('2026-11-10T15:55:00+00:00', '2026-11-10')
    assert rep['stale_teams'] == [] and max(r['date'] for r in h) == '2026-11-09'
    h0, rep0 = hn.fresh_nhl_history('2026-11-05T20:00:00+00:00', '2026-11-05')
    assert rep0['appended'] == 0
