"""CoS-054 (Bugs, Dec 23 2026): truncated Dec 18 JSONL rows in research/forward_tracker log/results made
research/bugs/settle_status.py (prewarm/audit) exit rc=1 via the frozen exp221_forward.log_rows json.loads
(research/strategy_lab/exp221_forward.py:70, no try/except). settle_status now reads tolerantly; the forward_tracker
JSONL writers append through ft_common.append_jsonl_locked (flock + newline-terminated batch + rollback on failed write)."""
import importlib.util
import json
import multiprocessing as mp
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'research' / 'forward_tracker'))
sys.path.insert(0, str(ROOT / 'research' / 'strategy_lab'))
sys.dont_write_bytecode = True
import ft_common as C  # noqa: E402


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


S = _load(ROOT / 'research' / 'bugs' / 'settle_status.py', 'settle_status_cos054')

# the real quarantined Dec 18 fragments (research/forward_tracker/quarantined_corrupt_2026-12-23.jsonl)
FRAG_LOG_TICKER = '{"sport":"nhl","market":"player_points","threshold":1,"player":"Shea Theodore","team":"VGK","game_id":"401892960","teams":"NYI@VGK","tip":"2026-12-18T19:00:00-08:00","event":"KXNHLPTS-26DEC18NYIVGK","ticker":"KXNHLPTS-26DEC18NYIVGK-VGKSTHEODORE27-1","model_vers'
FRAG_RES = '{"ticker":"KXNBA3PT-26DEC18CHISAS-SASVWEMBANYAMA1-4","result":"no","s'


def _logrow(tk, side='yes', **kw):
    r = dict(ticker=tk, side=side, sport='nhl', market='player_points', src='live', tip='2026-12-18T19:00:00-08:00',
             logged_at='2026-12-18T10:00:00-08:00', ask=0.5, bid=0.49)
    r.update(kw)
    return r


@pytest.fixture
def ft(tmp_path, monkeypatch):
    import exp221_forward as F
    d = tmp_path / 'ft'
    d.mkdir()
    monkeypatch.setattr(F.L, 'FT', str(d))
    S.JSONL_SKIPPED.clear()
    yield d, F
    S.JSONL_SKIPPED.clear()


def _write(p, lines):
    p.write_text(''.join((l if isinstance(l, str) else json.dumps(l)) + '\n' for l in lines))


# ---------------- settle_status.py ----------------

def test_tolerant_readers_match_frozen_on_clean_files(ft):
    d, F = ft
    _write(d / 'log.jsonl', [_logrow('KXNHLPTS-26DEC18NYIVGK-VGKSTHEODORE27-1'),
                             _logrow('KXNHLPTS-26DEC18NYIVGK-VGKSTHEODORE27-1', logged_at='2026-12-18T11:00:00-08:00'),
                             _logrow('KXNHLAST-26DEC18NYIVGK-VGKWKARLSSON71-1', src='seed'),
                             _logrow('KXNHLPTS-26DEC19NYIVGK-X-1', logged_at='2026-12-18T20:00:00-08:00')])
    _write(d / 'results.jsonl', [{'ticker': 'A', 'result': 'yes', 'status': 'finalized'},
                                 {'ticker': 'B', 'result': 'scalar', 'status': 'void'}])
    assert S._tolerant_log_rows(F, F.D9) == F.log_rows(F.D9)
    assert S._tolerant_results(F)[0] == F.results()[0]
    assert ('KXNHLPTS-26DEC18NYIVGK-VGKSTHEODORE27-1', 'yes') in F.log_rows(F.D9)
    assert S.JSONL_SKIPPED == {}


def test_settle_status_readers_skip_malformed_and_keep_valid(ft, capsys):
    d, F = ft
    good = _logrow('KXNHLPTS-26DEC18NYIVGK-VGKSTHEODORE27-2')
    _write(d / 'log.jsonl', [_logrow('KXNHLPTS-26DEC18NYIVGK-VGKSTHEODORE27-1'), FRAG_LOG_TICKER, good, '["-26DEC18"]'])
    _write(d / 'results.jsonl', [{'ticker': 'A', 'result': 'yes', 'status': 'finalized'}, FRAG_RES,
                                 {'ticker': 'C', 'result': 'no', 'status': 'finalized'}])
    with pytest.raises(json.JSONDecodeError):
        F.log_rows(F.D9)   # the frozen reader (pre-fix path) crashes
    last = S._tolerant_log_rows(F, F.D9)
    mine = sorted(k[0] for k in last if '26DEC18NYIVGK' in k[0])
    assert mine == ['KXNHLPTS-26DEC18NYIVGK-VGKSTHEODORE27-1', 'KXNHLPTS-26DEC18NYIVGK-VGKSTHEODORE27-2']
    res, _ = S._tolerant_results(F)
    assert res.get('A') == 'yes' and res.get('C') == 'no'
    assert S.JSONL_SKIPPED[str(d / 'log.jsonl')] == 2      # truncated fragment + non-object line (both contain -26DEC, so both reach json.loads)
    assert S.JSONL_SKIPPED[str(d / 'results.jsonl')] == 1
    err = capsys.readouterr().err
    assert 'skipped malformed JSONL line' in err and ':2:' in err
    warns = S.jsonl_skip_warnings()
    assert any('2 malformed JSONL line(s) skipped' in w for w in warns)


def test_need_lists_survives_corrupt_forward_tracker(ft):
    d, F = ft
    _write(d / 'log.jsonl', [FRAG_LOG_TICKER])
    _write(d / 'results.jsonl', [FRAG_RES])
    out = S._need_lists()
    assert isinstance(out, dict) and out


def test_jl_skips_bad_lines_and_counts(tmp_path):
    S.JSONL_SKIPPED.clear()
    p = tmp_path / 'x.jsonl'
    p.write_bytes(b'{"a":1}\n\n{"a":\n{"b":2}\n"str"\n')
    assert list(S._jl(p)) == [{'a': 1}, {'b': 2}]
    assert S.JSONL_SKIPPED[p] == 2, S.JSONL_SKIPPED
    S.JSONL_SKIPPED.clear()


# ---------------- forward_tracker append helper ----------------

def _read_all(p):
    b = Path(p).read_bytes()
    assert b == b'' or b.endswith(b'\n'), 'file must end with a newline'
    return [json.loads(l) for l in b.split(b'\n') if l.strip()]


def test_append_matches_old_format_and_creates_file(tmp_path):
    p = tmp_path / 'log.jsonl'
    rows = [{'leg': 'A', 'slot': 's', 'x': 'caf\u00e9'}, {'leg': 'B', 'slot': 's'}]
    assert C.append_jsonl_locked(p, rows) is False
    assert p.read_bytes() == ''.join(json.dumps(r, separators=(',', ':')) + '\n' for r in rows).encode()


def test_append_after_truncated_tail_starts_new_line(tmp_path):
    p = tmp_path / 'results.jsonl'
    p.write_bytes(b'{"ticker":"A"}\n' + FRAG_RES.encode())
    assert C.append_jsonl_locked(p, [{'ticker': 'B'}]) is True
    lines = p.read_bytes().split(b'\n')
    assert lines[1] == FRAG_RES.encode() and json.loads(lines[2]) == {'ticker': 'B'}


def test_failed_write_rolls_back_partial_row(tmp_path, monkeypatch):
    p = tmp_path / 'log.jsonl'
    p.write_bytes(b'{"leg":"A"}\n')
    before = p.read_bytes()
    real_write = os.write
    calls = []

    def enospc_after_partial(fd, buf):
        calls.append(1)
        if len(calls) == 1:
            return real_write(fd, bytes(buf)[:7])   # partial row lands on disk
        raise OSError(28, 'No space left on device')

    monkeypatch.setattr(C.os, 'write', enospc_after_partial)
    with pytest.raises(OSError):
        C.append_jsonl_locked(p, [{'leg': 'B', 'pad': 'x' * 50}])
    monkeypatch.setattr(C.os, 'write', real_write)
    assert p.read_bytes() == before
    C.append_jsonl_locked(p, [{'leg': 'C'}])
    assert [r['leg'] for r in _read_all(p)] == ['A', 'C']


def test_unserializable_row_writes_nothing(tmp_path):
    p = tmp_path / 'log.jsonl'
    p.write_bytes(b'{"leg":"A"}\n')
    with pytest.raises(TypeError):
        C.append_jsonl_locked(p, [{'leg': 'B'}, {'leg': object()}])
    assert p.read_bytes() == b'{"leg":"A"}\n'


def _worker(args):
    path, wid, n, size = args
    for i in range(n):
        row = {'w': wid, 'i': i, 'leg': f'{wid}-{i}', 'slot': 's', 'pad': 'y' * size}
        if i % 2:
            C.append_jsonl_locked(path, [row])
        else:
            C.append_rows(path, [row])
    return wid


def test_concurrent_appenders_never_interleave_or_truncate(tmp_path):
    p = tmp_path / 'log.jsonl'
    procs, per, size = 6, 40, 20000   # rows bigger than the 8 KB text buffer, so unlocked buffered writes could split
    with mp.get_context('fork').Pool(procs) as pool:
        pool.map(_worker, [(str(p), w, per, size) for w in range(procs)])
    rows = _read_all(p)
    assert len(rows) == procs * per
    assert {(r['w'], r['i']) for r in rows} == {(w, i) for w in range(procs) for i in range(per)}
    assert all(r['pad'] == 'y' * size for r in rows)


def test_append_rows_dedup_behaviour_unchanged(tmp_path):
    p = tmp_path / 'log.jsonl'
    r = lambda leg, ask, slot='s1': {'leg': leg, 'slot': slot, 'ask': ask, 'bid': 0.1, 'model_p': 0.5, 'cal_p': 0.5}
    assert C.append_rows(p, [r('A', 0.5)]) == (1, 0)
    assert C.append_rows(p, [r('A', 0.5)]) == (0, 1)
    assert C.append_rows(p, [r('A', 0.6, 's2')]) == (1, 0)
    assert C.append_rows(p, [r('A', 0.6, 's3')]) == (0, 1)  # same state as last row
    assert [x['ask'] for x in _read_all(p)] == [0.5, 0.6]
