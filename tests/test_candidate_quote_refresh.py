"""Public NHL candidate refresh: temporary DBs and fake HTTP only."""
import json
from datetime import datetime, timedelta, timezone

from recorder.kalshi_alt import capture
from recorder.sources import Sources
from recorder.storage import connect
from engine.quote_freshness import ticket_freshness

NOW = datetime(2026, 10, 28, 22, tzinfo=timezone.utc)
EVENT = dict(event_id='e', league='nhl', home='Washington Capitals',
             away='Philadelphia Flyers', start_utc='2026-10-28T23:30:00+00:00')


class PublicPoints:
    def __init__(self):
        self.urls = []
        self.fetched_at = {}

    def get(self, url):
        assert 'series_ticker=KXNHLPTS' in url
        assert 'with_nested_markets=true' in url
        self.urls.append(url)
        self.fetched_at[url] = NOW.isoformat()
        return json.dumps(dict(events=[dict(
            title='Philadelphia at Washington', event_ticker='KXNHLPTS-26OCT28PHIWSH',
            markets=[dict(ticker='point', status='active', yes_sub_title='Trevor Zegras: 2+',
                          yes_ask=18, no_ask=86)])])).encode()


def test_shared_throttle_receipts_and_freshness():
    c = connect(':memory:')
    client = PublicPoints()
    try:
        def pull(at, slot, **kwargs):
            src = Sources(c, client, at, slot)
            src.today_only = True
            return capture(src, 'nhl', [EVENT], only_series=('KXNHLPTS',), **kwargs)

        assert pull(NOW, 'first', min_interval=120) == {'KXNHLPTS': 1}
        assert pull(NOW + timedelta(seconds=119), 'skip', min_interval=120) == {}
        # The ordinary recorder sees the same reservation and retains its 5m floor.
        assert pull(NOW + timedelta(seconds=120), 'ordinary') == {}
        assert pull(NOW + timedelta(seconds=120), 'next', min_interval=120) == {'KXNHLPTS': 1}
        assert len(client.urls) == 2  # no catalog, per-player or duplicate calls
        row = c.execute('SELECT * FROM kalshi_ladder_snapshot ORDER BY id DESC').fetchone()
        assert (row['event_id'], row['market'], row['line'], row['no_ask']) == ('e', 'PROP:player_points', 1.5, .86)
        # Capture time comes from transport, never the newer run/rebuild clock.
        assert row['fetched_at'] == NOW.isoformat()
        assert c.execute('SELECT count(*) FROM raw_blob').fetchone()[0] == 2
        ticket = [dict(legs=[dict(ask=row['no_ask'], shown_at=row['fetched_at'])])]
        assert ticket_freshness(ticket, NOW + timedelta(minutes=2))['status'] == 'READY'
        assert ticket_freshness(ticket, NOW + timedelta(minutes=6))['status'] == 'NOT-READY'
    finally:
        c.close()


def test_candidate_refresh_replays_public_receipt(tmp_path, monkeypatch):
    import app
    from recorder import kalshi_refresh as refresh
    master = tmp_path / 'master.db'
    monkeypatch.setattr(app, 'DB', str(master))
    app.init()
    monkeypatch.setenv('MB_DATA_DIR', str(tmp_path))
    monkeypatch.setattr(refresh, 'connect', lambda: connect(tmp_path / 'recorder.db'))
    monkeypatch.setattr(refresh, 'today_games', lambda leagues: [EVENT])
    client = PublicPoints()
    monkeypatch.setattr(refresh, 'Client', lambda **kwargs: client)
    result = refresh.refresh(candidate_points=True, budget=8)
    assert result['quotes'] == 2 and result['errors'] == []
    with app.db() as c:
        row = c.execute("SELECT q.*,r.source_url FROM quotes q JOIN receipts r ON r.id=q.receipt_id WHERE selection='under'").fetchone()
        assert row['price'] == .86 and row['fetched_at'] == NOW.isoformat()
        assert 'series_ticker=KXNHLPTS' in row['source_url']
    # Same shared series reservation suppresses a second immediate pull.
    assert refresh.refresh(candidate_points=True, budget=8)['quotes'] == 0
    assert len(client.urls) == 1


def test_backoff_and_empty_slate_never_open_http(tmp_path, monkeypatch):
    import time
    from recorder import kalshi_refresh as refresh
    monkeypatch.setenv('MB_DATA_DIR', str(tmp_path))
    path = tmp_path / 'recorder.db'
    c = connect(path)
    c.execute('INSERT INTO http_backoff VALUES(?,?)', (refresh.ORIGIN, time.time() + 3600))
    c.commit()
    c.close()
    monkeypatch.setattr(refresh, 'connect', lambda: connect(path))
    monkeypatch.setattr(refresh, 'Client', lambda **kw: (_ for _ in ()).throw(AssertionError('HTTP forbidden')))
    assert 'backoff' in refresh.refresh(candidate_points=True)['skipped']
    c = connect(path)
    c.execute('DELETE FROM http_backoff')
    c.commit()
    c.close()
    monkeypatch.setattr(refresh, 'today_games', lambda leagues: [])
    assert refresh.refresh(candidate_points=True) == {'skipped': 'no upcoming games', 'quotes': 0}
