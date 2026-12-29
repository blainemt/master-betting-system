"""HTTP rate limits use bounded server deadlines without touching live storage."""
import io
import sqlite3
from email.message import Message
from urllib.error import HTTPError

import pytest

from recorder.http import Client


@pytest.mark.parametrize('retry_after,seconds', [
    (None, 300), ('', 300), ('invalid', 300),
    ('Wed, 21 Oct 2026 07:28:00 GMT', 300),
    ('NaN', 300), ('inf', 300), ('-inf', 300),
    ('-5', 30), ('0', 30), ('29', 30), ('30', 30),
    ('120', 120), (' 120.5 ', 120.5), ('900', 900), ('3600', 900),
])
@pytest.mark.parametrize('route', ['robots', 'api'])
def test_retry_after_persisted(monkeypatch, retry_after, seconds, route):
    monkeypatch.setattr('recorder.http.time.time', lambda: 1000)
    headers = Message()
    if retry_after is not None:
        headers['Retry-After'] = retry_after
    opened = []

    def opener(req, timeout):
        opened.append(req.full_url)
        if route == 'robots' or not req.full_url.endswith('/robots.txt'):
            raise HTTPError(req.full_url, 429, 'rate limited', headers, None)
        return io.BytesIO(b'')

    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE http_backoff(origin TEXT PRIMARY KEY, blocked_until REAL)')
        client = Client(opener=opener, sleep=lambda _: None, backoff=db)
        with pytest.raises(HTTPError):
            client.get('https://example.test/api')
        assert db.execute('SELECT * FROM http_backoff').fetchone() == ('https://example.test', 1000 + seconds)
        with pytest.raises(RuntimeError, match='HTTP backoff'):
            Client(opener=opener, backoff=db).get('https://example.test/api')
        assert len(opened) == (1 if route == 'robots' else 2)


@pytest.mark.parametrize('retry_after', [None, '30', '900', 'invalid'])
def test_403_stays_six_hours(monkeypatch, retry_after):
    monkeypatch.setattr('recorder.http.time.time', lambda: 1000)
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE http_backoff(origin TEXT PRIMARY KEY, blocked_until REAL)')
        Client(backoff=db).block('https://example.test', 403, retry_after)
        assert db.execute('SELECT blocked_until FROM http_backoff').fetchone()[0] == 22600


def test_public_client_forwards_retry_after(tmp_path, monkeypatch):
    from engine.nhl_prop_supply import PublicClient
    import json
    monkeypatch.setattr('recorder.http.time.time', lambda: 1000)
    client = PublicClient(None, tmp_path)
    client.block('https://example.test', 429, '45')
    assert json.loads(client.blockfile.read_text()) == {'until': 1045, 'code': 429}
