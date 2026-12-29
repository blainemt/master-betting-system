"""CoS-083(a): api.dabble.com returns Cloudflare HTTP 403 for the bare 'Mozilla/5.0' User-Agent
(and for urllib's default UA) but HTTP 200 for a curl-style UA (Dabble Picks 182a6d940).

scripts/dabble_1q_capture.py has no UA of its own: it calls feeds.dabble_board._get, so the
header it sends is feeds.dabble_board.UA. feeds/football_boards.py imports the same UA.
All HTTP is mocked here; nothing touches the network or data/."""
import importlib.util
import io
import json
import urllib.request
from pathlib import Path

from feeds import dabble_board, football_boards

ROOT = Path(__file__).resolve().parents[1]
VERIFIED_UA = 'curl/8.5.0'


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _Resp(io.BytesIO):
    status = 200
    def __enter__(self): return self
    def __exit__(self, *a): return False


def _capture_requests(monkeypatch, payload):
    seen = []
    def fake_urlopen(req, timeout=None):
        seen.append(req)
        return _Resp(json.dumps(payload).encode())
    monkeypatch.setattr(urllib.request, 'urlopen', fake_urlopen)
    return seen


def _ua(req):
    # urllib capitalizes header names: 'User-agent'
    return req.get_header('User-agent')


def test_board_helper_uses_verified_curl_ua():
    assert dabble_board.UA['User-Agent'] == VERIFIED_UA
    assert 'Mozilla' not in dabble_board.UA['User-Agent']


def test_board_get_sends_curl_ua(monkeypatch):
    seen = _capture_requests(monkeypatch, {'data': {}})
    dabble_board._get(dabble_board.API + '/competitions/active')
    assert len(seen) == 1
    assert 'api.dabble.com' in seen[0].full_url
    assert _ua(seen[0]) == VERIFIED_UA


def test_1q_capture_sends_curl_ua_not_mozilla(monkeypatch, tmp_path):
    dab = _load('dab_cos083', 'scripts/dabble_1q_capture.py')
    monkeypatch.setattr(dab, 'OUT', tmp_path)
    seen = _capture_requests(monkeypatch, {'data': {'activeCompetitions': []}})
    dab.capture()
    assert seen, 'capture() made no request'
    for req in seen:
        assert 'api.dabble.com' in req.full_url
        assert _ua(req) == VERIFIED_UA
        assert 'Mozilla' not in (_ua(req) or '')


def test_football_boards_shares_curl_ua():
    assert football_boards.UA['User-Agent'] == VERIFIED_UA


def test_sources_have_no_mozilla_ua():
    for rel in ('feeds/dabble_board.py', 'scripts/dabble_1q_capture.py', 'feeds/football_boards.py'):
        assert 'Mozilla/5.0' not in (ROOT / rel).read_text(), rel
