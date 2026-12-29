"""BUG-046: truncated jsonl tails (Dec 15 restore) broke forward tracker appends and the CBB shadow capture."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'research/forward_tracker'))
import ft_common as C  # noqa: E402


def _row(leg, slot='s1'):
    return {'leg': leg, 'slot': slot, 'ask': 0.8, 'bid': 0.79, 'model_p': 0.8, 'cal_p': 0.8}


def test_append_rows_after_truncated_tail_keeps_new_rows_readable(tmp_path):
    p = tmp_path / 'log.jsonl'
    p.write_text(json.dumps(_row('A')) + '\n' + '{"leg":"B","slot":"s1","ask":0.4')  # cut mid-line, no newline
    n_new, _ = C.append_rows(p, [_row('C')])
    assert n_new == 1
    lines = p.read_text().splitlines()
    assert len(lines) == 3
    assert json.loads(lines[0])['leg'] == 'A'
    assert json.loads(lines[2])['leg'] == 'C'
    assert [r['leg'] for r in C.read_jsonl(p)] == ['A', 'C']


def test_append_rows_normal_file_unchanged_behaviour(tmp_path):
    p = tmp_path / 'log.jsonl'
    p.write_text(json.dumps(_row('A')) + '\n')
    C.append_rows(p, [_row('C')])
    assert [r['leg'] for r in C.read_jsonl(p)] == ['A', 'C']
    assert p.read_text().count('\n') == 2


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_shadow_append_jsonl_survives_truncated_tail(tmp_path):
    sc = _load(ROOT / 'research/cbb_track_2026-11-30/shadow_capture.py', 'shadow_capture_bug046')
    sc.must_write_shadow = lambda path: None
    p = tmp_path / 'forecasts.jsonl'
    p.write_text(json.dumps({'run_id': 'r1', 'game_id': 1}) + '\n' + '{"run_id": "r2", "game_id": 2, "home": "Que')
    added = sc.append_jsonl(p, [{'run_id': 'r3', 'game_id': 3}], ('run_id', 'game_id'))
    assert added == 1
    lines = p.read_text().splitlines()
    assert len(lines) == 3
    assert json.loads(lines[2]) == {'run_id': 'r3', 'game_id': 3}
    # dedupe still works on the readable rows
    assert sc.append_jsonl(p, [{'run_id': 'r1', 'game_id': 1}], ('run_id', 'game_id')) == 0


def test_logger_cbb_skips_unreadable_forecast_lines():
    src = (ROOT / 'research/forward_tracker/logger.py').read_text()
    assert 'bad_lines += 1' in src and 'unreadable forecast lines skipped' in src
