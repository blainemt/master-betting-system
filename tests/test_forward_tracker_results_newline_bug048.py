"""BUG-048: forward tracker results.jsonl lost its trailing newline in the Dec 15 restore; grader appends must not glue rows."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'research/forward_tracker'))
import ft_common as C  # noqa: E402
import grader as G  # noqa: E402


def _setup(tmp_path, monkeypatch, tail_newline):
    res = tmp_path / 'results.jsonl'
    body = json.dumps({'ticker': 'OLD', 'result': 'no'})
    res.write_text(body + ('\n' if tail_newline else ''))
    monkeypatch.setattr(G, 'RES', res)
    monkeypatch.setattr(C, 'kalshi_markets', lambda event=None, status=None: [
        {'ticker': 'NEW1', 'status': 'finalized', 'result': 'yes'},
        {'ticker': 'NEW2', 'status': 'finalized', 'result': 'no'}])
    return res


def test_append_after_missing_trailing_newline_keeps_rows_readable(tmp_path, monkeypatch):
    res = _setup(tmp_path, monkeypatch, tail_newline=False)
    cache = {'OLD': {'ticker': 'OLD', 'result': 'no'}}
    assert G.fetch_results({'EV'}, cache, {'OLD', 'NEW1', 'NEW2'}) == 2
    rows = [json.loads(l) for l in res.read_text().splitlines()]
    assert [r['ticker'] for r in rows] == ['OLD', 'NEW1', 'NEW2']
    assert len(C.read_jsonl(res)) == 3
    assert res.read_text().endswith('\n')


def test_normal_file_unchanged_behaviour(tmp_path, monkeypatch):
    res = _setup(tmp_path, monkeypatch, tail_newline=True)
    cache = {'OLD': {'ticker': 'OLD', 'result': 'no'}}
    assert G.fetch_results({'EV'}, cache, {'OLD', 'NEW1', 'NEW2'}) == 2
    assert [json.loads(l)['ticker'] for l in res.read_text().splitlines()] == ['OLD', 'NEW1', 'NEW2']
    assert '\n\n' not in res.read_text()
