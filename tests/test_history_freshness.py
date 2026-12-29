"""Point-in-time NBA team-history refresh + loud staleness check (2026-11-10)."""
import json
from pathlib import Path

import pytest

from models import history_freshness as hf

ROOT = Path(__file__).resolve().parents[1]


def row(gid, day, home, away, **kw):
    return dict(sport='nba', gid=gid, date=day, season=2026, home=home, away=away,
                home_score=100., away_score=90., pace=100., home_eff=100., away_eff=90., id_aliases=[gid], **kw)


def final(gid, day, home, away, start, known):
    return dict(gid=gid, start_utc=start, start_day=day, home=home, away=away, home_score=101., away_score=99.,
                neutral=False, known_at=known, evidence='test')


BASE = [row('1', '2026-11-03', 'BOS', 'NYK'), row('2', '2026-11-04', 'LAL', 'GSW')]
F_OLD = final('1', '2026-11-03', 'BOS', 'NYK', '2026-11-04T00:00Z', '2026-11-04T03:00:00+00:00')
F_NEW = final('3', '2026-11-05', 'BOS', 'LAL', '2026-11-06T00:00Z', '2026-11-06T03:00:00+00:00')


def test_complete_history_is_unchanged_and_passes(monkeypatch):
    monkeypatch.setattr(hf, 'box_totals', lambda *a, **k: None)
    h, added = hf.refresh(BASE, '2026-11-05T21:15:00+00:00', {'1': F_OLD})
    assert h == BASE and added == []
    hf.require_fresh(BASE, '2026-11-05T21:15:00+00:00', target_day='2026-11-05', finals={'1': F_OLD})


def test_missing_known_final_fails_loudly():
    finals = {'1': F_OLD, '3': F_NEW}
    with pytest.raises(hf.StaleHistoryError) as ex:
        hf.require_fresh(BASE, '2026-11-06T21:15:00+00:00', target_day='2026-11-06', finals=finals)
    assert 'BOS' in str(ex.value) and 'LAL' in str(ex.value)
    rep = hf.audit(BASE, '2026-11-06T21:15:00+00:00', target_day='2026-11-06', finals=finals)
    bos = next(r for r in rep['teams'] if r['team'] == 'BOS')
    assert bos['last_included'] == '2026-11-03' and bos['latest_known_final'] == '2026-11-05'


def test_refresh_appends_without_touching_existing_rows(monkeypatch):
    monkeypatch.setattr(hf, 'box_totals', lambda *a, **k: None)
    before = json.dumps(BASE, sort_keys=True)
    h, added = hf.refresh(BASE, '2026-11-06T21:15:00+00:00', {'1': F_OLD, '3': F_NEW})
    assert json.dumps(BASE, sort_keys=True) == before and h[:2] == BASE
    assert [r['gid'] for r in added] == ['3'] and added[0]['pace'] is None and not added[0]['rates_from_box']
    hf.require_fresh(h, '2026-11-06T21:15:00+00:00', target_day='2026-11-06', finals={'1': F_OLD, '3': F_NEW})


def test_alias_and_physical_duplicates_not_reappended(monkeypatch):
    monkeypatch.setattr(hf, 'box_totals', lambda *a, **k: None)
    base = [dict(row('X9', '2026-11-05', 'BOS', 'LAL'), id_aliases=['X9', '3'])]
    assert hf.refresh(base, '2026-11-06T21:15:00+00:00', {'3': F_NEW})[1] == []
    base = [row('X9', '2026-11-05', 'BOS', 'LAL')]
    assert hf.refresh(base, '2026-11-06T21:15:00+00:00', {'3': F_NEW})[1] == []


def test_recorder_respects_as_of(tmp_path):
    import sqlite3, zlib
    db = tmp_path / 'r.db'
    con = sqlite3.connect(db)
    con.execute('CREATE TABLE raw_blob(id INTEGER PRIMARY KEY, source, league, url, body, sha256, fetched_at)')
    ev = dict(id='3', date='2026-11-06T00:00Z', season=dict(type=2), competitions=[dict(
        status=dict(type=dict(completed=True)), competitors=[
            dict(homeAway='home', score='101', team=dict(id='2', abbreviation='BOS')),
            dict(homeAway='away', score='99', team=dict(id='13', abbreviation='LAL'))])])
    con.execute('INSERT INTO raw_blob VALUES(1,?,?,?,?,?,?)', ('ESPN scoreboard', 'nba', 'u',
                zlib.compress(json.dumps(dict(events=[ev])).encode()), 'x', '2026-11-06T03:00:00+00:00'))
    con.commit(); con.close()
    assert hf.recorder_finals('2026-11-06T02:59:00+00:00', db=db) == {}
    got = hf.recorder_finals('2026-11-06T03:01:00+00:00', db=db)
    assert got['3']['home'] == 'BOS' and got['3']['home_score'] == 101.


def test_future_target_and_same_day_finals_excluded_from_audit():
    late = final('4', '2026-11-06', 'BOS', 'MIA', '2026-11-07T00:00Z', '2026-11-07T03:00:00+00:00')
    rep = hf.audit(BASE, '2026-11-07T21:15:00+00:00', target_day='2026-11-06', finals={'1': F_OLD, '4': late})
    assert rep['stale_teams'] == []


@pytest.mark.skipif(not hf.SNAPSHOT.exists() or not (ROOT / 'data/raw/nba_box').exists(), reason='repo data absent')
def test_box_rates_reproduce_snapshot_definition():
    snap = [r for r in json.loads(hf.SNAPSHOT.read_text())['nba'] if r['date'] >= '2026-10-20' and r.get('pace')]
    n = 0
    for r in snap:
        b = hf.box_totals(r['gid'])
        if not b or set(b['teams']) != {r['home'], r['away']}:
            continue
        poss, pace = hf.rates(b, r['home'], r['away'])
        assert abs(pace - r['pace']) < 0.011, r['gid']
        assert abs(100 * r['home_score'] / poss - r['home_eff']) < 0.02, r['gid']
        n += 1
    assert n >= 50


def test_serving_adapter_still_abstains_for_uncertified_nba():
    from models import gamelines_certified as gc
    ev = dict(event_id='x', home_abbr='BOS', away_abbr='LAL', state='pre')
    assert gc.probability('nba', '2026-11-10', ev, 'TOTAL', 'over', 220.5) is None


def test_serving_adapter_routes_nba_through_freshness_and_abstains_when_stale(monkeypatch, tmp_path):
    from models import gamelines_certified as gc
    reg = tmp_path / 'reg.json'
    reg.write_text(json.dumps({'cells': {'nba:TOTAL:over:x': {'certified': True}}}))
    monkeypatch.setattr(gc, 'REGISTRY', reg)
    calls = []

    def stale(as_of, day):
        calls.append(day)
        raise hf.StaleHistoryError('test stale')
    monkeypatch.setattr(hf, 'fresh_nba_history', stale)
    ev = dict(event_id='x', home_abbr='BOS', away_abbr='LAL', state='pre')
    assert gc.probability('nba', '2026-11-10', ev, 'TOTAL', 'over', 220.5) is None
    assert calls == ['2026-11-10']


def test_serving_adapter_nhl_refreshes_and_abstains_when_stale(monkeypatch, tmp_path):
    # 2026-11-10 (later): NHL now refreshes point-in-time (models.history_freshness_nhl);
    # it abstains only when the refresh check raises.
    from models import gamelines_certified as gc, history_freshness_nhl as hn
    reg = tmp_path / 'reg.json'
    reg.write_text(json.dumps({'cells': {'nhl:TOTAL:over:x': {'certified': True}}}))
    monkeypatch.setattr(gc, 'REGISTRY', reg)
    seen = []
    monkeypatch.setattr(gc, 'forecast_game', lambda sport, day, game, history, *a, **k: seen.append(max(r['date'] for r in history)) or {'eligible': True})
    ev = dict(event_id='x', home_abbr='BOS', away_abbr='TOR', state='pre')
    assert gc.probability('nhl', '2026-11-10', ev, 'TOTAL', 'over', 5.5) == {'eligible': True} and seen[-1] > '2026-11-04'
    def boom(*a, **k):
        raise hf.StaleHistoryError('test')
    monkeypatch.setattr(hn, 'fresh_nhl_history', boom)
    assert gc.probability('nhl', '2026-11-10', ev, 'TOTAL', 'over', 5.5) is None and len(seen) == 1
