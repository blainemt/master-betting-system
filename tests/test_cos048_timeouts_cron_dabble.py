"""Bugs Dec 23 2026: CoS-048 (append_leg_grades timeout, opencode_cron game_lines_capture rc=2 lock-held)
and Blindspots QA-0750 #2 (dabble_1q_capture persistent HTTP 403 loop). All HTTP and subprocesses mocked."""
import email.message
import fcntl
import importlib.util
import io
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ------------------------------------------------------------------ append_leg_grades
@pytest.fixture
def alg(tmp_path, monkeypatch):
    monkeypatch.setenv('LEG_GRADES_CACHE_DIR', str(tmp_path / 'cache'))
    m = _load('alg_cos048', 'scripts/results_grading/append_leg_grades.py')
    m.CACHE_DIR = str(tmp_path / 'cache')
    m.HTTP_RPS = 0  # no pacing delay in unit tests
    m._pace.update({'next': 0.0, 'pause_until': 0.0, '429_streak': 0})
    m._deadline[0] = None
    monkeypatch.setattr(m.time, 'sleep', lambda s: None)
    return m


def test_get_json_retries_429_then_succeeds(alg, monkeypatch):
    calls = []

    def fake(url):
        calls.append(url)
        if len(calls) < 3:
            return 429, b'', {'Retry-After': '1'}
        return 200, b'{"market": {"ticker": "X"}}', {}
    monkeypatch.setattr(alg, '_http_get', fake)
    assert alg.get_json('/trade-api/v2/markets/X') == (200, {'market': {'ticker': 'X'}})
    assert len(calls) == 3
    assert alg._stats['http_429'] == 2


def test_get_json_404_no_retry_and_errors_capped(alg, monkeypatch):
    n = []
    monkeypatch.setattr(alg, '_http_get', lambda url: (n.append(1), (404, b'', {}))[1])
    assert alg.get_json('/x') == (404, None)
    assert len(n) == 1
    n.clear()

    def boom(url):
        n.append(1)
        raise TimeoutError('read timed out')
    monkeypatch.setattr(alg, '_http_get', boom)
    assert alg.get_json('/y') == ('err', None)
    assert len(n) == alg.HTTP_TRIES <= 6
    assert alg.HTTP_TIMEOUT <= 15


def test_get_json_budget_exhausted_returns_budget_without_request(alg, monkeypatch):
    monkeypatch.setattr(alg, '_http_get', lambda url: pytest.fail('request after budget'))
    alg._deadline[0] = time.monotonic() - 1
    assert alg.get_json('/z') == ('budget', None)
    alg._deadline[0] = None


def test_pmap_bounded_concurrency_and_order(alg, monkeypatch):
    alg.HTTP_WORKERS = 4
    active, peak, lock = [0], [0], threading.Lock()

    def fn(x):
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        barrier.wait()
        with lock:
            active[0] -= 1
        return x * 2
    barrier = threading.Barrier(4, timeout=5)  # passes only if 4 workers run at once
    assert alg._pmap(fn, range(20)) == [x * 2 for x in range(20)]
    assert 1 < peak[0] <= 4


def test_get_market_distinguishes_failure_from_missing(alg, monkeypatch):
    monkeypatch.setattr(alg, 'get_json', lambda p, tries=None: ('err', None))
    assert alg.get_market('T') == (None, 'fetch_failed')
    monkeypatch.setattr(alg, 'get_json', lambda p, tries=None: (404, None))
    assert alg.get_market('T') == (None, None)


def test_market_cache_roundtrip(alg):
    assert alg._cache_get('KXMVE-A') is None
    alg._cache_put('KXMVE-A', {'ticker': 'KXMVE-A', 'result': 'yes'}, 'live')
    assert alg._cache_get('KXMVE-A') == ({'ticker': 'KXMVE-A', 'result': 'yes'}, 'live')


def test_leg_results_failed_batch_reported_not_unfinalized(alg, monkeypatch):
    def fake(path, tries=None):
        if 'historical' in path:
            return 'err', None
        # live batch answers but omits BAD (e.g. archived leg); the historical fallback then fails
        return 200, {'markets': [{'ticker': 'GOOD', 'result': 'yes', 'status': 'finalized'}]}
    monkeypatch.setattr(alg, 'get_json', fake)
    failed = set()
    out = alg.get_leg_results(['GOOD', 'BAD'], failed)
    assert 'GOOD' in out and 'BAD' not in out
    # both in one batch: live batch failed -> BAD unknown -> failed
    assert failed == {'BAD'}


def _write_jsonl(p, rows):
    p.write_text(''.join(json.dumps(r) + '\n' for r in rows))


def test_main_defers_failed_ticket_and_keeps_schema(alg, tmp_path, monkeypatch, capsys):
    jl = tmp_path / 'combos.jsonl'
    t_ok, t_bad = 'KXMVE-OK', 'KXMVE-BAD'
    _write_jsonl(jl, [{'event': 'settlement', 'ticker': t_ok, 'ref_id': 'r_ok'},
                      {'event': 'settlement', 'ticker': t_bad, 'ref_id': 'r_bad'}])
    monkeypatch.setattr(alg, 'JSONL', str(jl))
    monkeypatch.setattr(alg, 'REPO', str(tmp_path))
    monkeypatch.setattr(alg, 'PLACEMENT_DIRS', [])

    def gm(t):
        legs = [{'market_ticker': 'KXLEG-' + t, 'side': 'yes'}]
        return {'ticker': t, 'result': 'yes', 'mve_selected_legs': legs}, 'live'
    monkeypatch.setattr(alg, 'get_market_cached', gm)

    def glr(tickers, failed_out=None):
        tickers = set(tickers)
        failed_out.add('KXLEG-' + t_bad)
        return {'KXLEG-' + t_ok: {'result': 'yes', 'status': 'finalized', 'expiration_value': None}}
    monkeypatch.setattr(alg, 'get_leg_results', glr)
    out = tmp_path / 'out.jsonl'
    monkeypatch.setattr(sys, 'argv', ['x', '--out', str(out)])
    alg.main()
    rows = [json.loads(l) for l in out.read_text().splitlines()]
    assert [r['ticker'] for r in rows] == [t_ok]
    assert rows[0]['row_type'] == 'leg_grades' and rows[0]['legs'][0]['outcome'] == 'hit'
    rep = json.loads(capsys.readouterr().out.split('\n}')[0] + '\n}')
    assert rep['deferred_fetch_failed'] == 1
    assert jl.read_text().count('\n') == 2  # --out never touches the jsonl


# ------------------------------------------------------------------ opencode_cron
@pytest.fixture
def cron():
    return _load('cron_cos048', 'research/freebuff_runs/opencode_cron.py')


LOCK_ERR = ("usage: capture_game_lines.py [-h] [--db DB]\n"
            "capture_game_lines.py: error: another game-lines capture is running\n")


def test_cron_lock_held_by_live_loop_is_clean_skip(cron, monkeypatch):
    monkeypatch.setattr(cron, 'sh', lambda cmd, timeout=600, cwd=None: (2, '', LOCK_ERR))
    monkeypatch.setattr(cron, '_game_lines_loop_lock_holder', lambda lock_path=None: 3112787)
    rc, info = cron.job_game_lines_capture()
    assert rc == 0 and info['skipped'] == 'skipped-lock-held' and info['lock_holder_pid'] == 3112787


def test_cron_rc2_without_live_loop_holder_stays_failure(cron, monkeypatch):
    monkeypatch.setattr(cron, 'sh', lambda cmd, timeout=600, cwd=None: (2, '', LOCK_ERR))
    monkeypatch.setattr(cron, '_game_lines_loop_lock_holder', lambda lock_path=None: None)
    assert cron.job_game_lines_capture()[0] == 2
    # argparse usage error (rc=2) without the lock message is a real failure even if a daemon holds the lock
    monkeypatch.setattr(cron, 'sh', lambda cmd, timeout=600, cwd=None: (2, '', 'error: unrecognized arguments: --x'))
    monkeypatch.setattr(cron, '_game_lines_loop_lock_holder', lambda lock_path=None: 3112787)
    assert cron.job_game_lines_capture()[0] == 2
    monkeypatch.setattr(cron, 'sh', lambda cmd, timeout=600, cwd=None: (1, '', 'errors'))
    assert cron.job_game_lines_capture()[0] == 1
    monkeypatch.setattr(cron, 'sh', lambda cmd, timeout=600, cwd=None: (0, '{}', ''))
    assert cron.job_game_lines_capture()[0] == 0


def _fake_proc(root, pid, argv):
    d = root / str(pid)
    d.mkdir(parents=True)
    (d / 'cmdline').write_bytes(b'\0'.join(a.encode() for a in argv) + b'\0')


def test_lock_holder_detection_requires_loop_default_db(cron, tmp_path, monkeypatch):
    lock = tmp_path / 'game_lines.db.capture.lock'
    lock.write_text('')
    proc = tmp_path / 'proc'
    proc.mkdir()
    real_open = open

    def fake_open(path, *a, **k):
        if path == '/proc/locks':
            st = os.stat(lock)
            dev = '%02x:%02x' % (os.major(st.st_dev), os.minor(st.st_dev))
            return io.StringIO('1: FLOCK  ADVISORY  WRITE 4242 %s:%d 0 EOF\n' % (dev, st.st_ino))
        if isinstance(path, str) and path.startswith('/proc/') and path.endswith('/cmdline'):
            return real_open(str(proc / path[len('/proc/'):]), *a, **k)
        return real_open(path, *a, **k)
    monkeypatch.setattr(cron, 'open', fake_open, raising=False)
    assert cron._flock_holder_pids(str(lock)) == [4242]
    _fake_proc(proc, 4242, ['python3', '-u', 'scripts/capture_game_lines.py', '--loop', '--interval', '300'])
    assert cron._game_lines_loop_lock_holder(str(lock)) == 4242
    # one-shot holder (no --loop) is not treated as the daemon
    (proc / '4242' / 'cmdline').write_bytes(b'python3\0scripts/capture_game_lines.py\0')
    assert cron._game_lines_loop_lock_holder(str(lock)) is None
    # loop on another db
    (proc / '4242' / 'cmdline').write_bytes(
        b'python3\0scripts/capture_game_lines.py\0--db\0data/raw/gap_capture/cbb_game_lines.sqlite3\0--loop\0')
    assert cron._game_lines_loop_lock_holder(str(lock)) is None


def test_live_lock_holder_matches_running_daemon(cron):
    holder = cron._game_lines_loop_lock_holder()
    if holder is None:
        pytest.skip('no live game-lines --loop daemon holds the lock right now')
    argv = open('/proc/%d/cmdline' % holder, 'rb').read().replace(b'\0', b' ').decode()
    assert 'capture_game_lines.py' in argv and '--loop' in argv


# ------------------------------------------------------------------ dabble_1q_capture
@pytest.fixture
def dab(tmp_path, monkeypatch):
    m = _load('dab_cos048', 'scripts/dabble_1q_capture.py')
    monkeypatch.setattr(m, 'OUT', tmp_path)
    return m


def _403():
    h = email.message.Message()
    h['Server'] = 'cloudflare'
    return urllib.error.HTTPError('https://api.dabble.com/competitions/active', 403, 'Forbidden', h, None)


def test_dabble_backoff_schedule(dab):
    assert [dab.backoff_seconds(n) for n in (1, 2, 3, 4)] == [1200, 2400, 4800, 9600]
    assert dab.backoff_seconds(50) == dab.BACKOFF_CAP


def test_dabble_persistent_403_backs_off_and_logs_structured(dab, tmp_path, capsys):
    calls = []

    def fail():
        calls.append(1)
        raise _403()
    st = dab.LoopState()
    t = 1_000_000.0
    attempts_at = []
    for i in range(60):  # 60 loop ticks x 20 min = 20 h of ticking
        before = len(calls)
        assert dab.loop_step(st, now_epoch=t, capture_fn=fail, in_window=True) == dab.BASE_SLEEP
        if len(calls) > before:
            attempts_at.append(t)
        t += dab.BASE_SLEEP
    assert len(calls) < 20  # old code: 60 attempts (one per tick)
    gaps = [b - a for a, b in zip(attempts_at, attempts_at[1:])]
    assert gaps[:3] == [1200, 2400, 4800]
    assert max(gaps) <= dab.BACKOFF_CAP + dab.BASE_SLEEP
    lines = [json.loads(l) for l in capsys.readouterr().out.splitlines()]
    fails = [l for l in lines if l['event'] == 'capture_failed']
    assert fails and all(l['kind'] == 'http_403' and l['http_status'] == 403 for l in fails)
    assert fails[0]['server'] == 'cloudflare'
    assert any(l['level'] == 'alert' for l in fails)
    assert any(l['event'] == 'backoff_skip' for l in lines)
    status = json.loads((tmp_path / 'capture_status.json').read_text())
    assert status['kind'] == 'http_403' and status['consecutive_403'] >= 3


def test_dabble_recovers_and_resets_backoff(dab, capsys):
    st = dab.LoopState()

    def fail():
        raise _403()
    dab.loop_step(st, now_epoch=0.0, capture_fn=fail, in_window=True)
    assert st.consecutive_failures == 1
    dab.loop_step(st, now_epoch=5000.0, capture_fn=lambda: None, in_window=True)
    assert st.consecutive_failures == 0 and st.next_attempt == 0.0
    assert 'capture_recovered' in capsys.readouterr().out


def test_dabble_pause_flag_and_window_skip_fetch(dab, tmp_path):
    st = dab.LoopState()
    (tmp_path / 'capture.pause').write_text('')
    dab.loop_step(st, now_epoch=0.0, capture_fn=lambda: pytest.fail('fetched while paused'), in_window=True)
    assert json.loads((tmp_path / 'capture_status.json').read_text())['event'] == 'paused'
    (tmp_path / 'capture.pause').unlink()
    dab.loop_step(st, now_epoch=0.0, capture_fn=lambda: pytest.fail('fetched outside window'), in_window=False)


def test_dabble_non_403_error_classified(dab):
    kind, info = dab.classify_error(OSError(28, 'No space left on device'))
    assert kind == 'OSError' and 'No space' in info['error']
