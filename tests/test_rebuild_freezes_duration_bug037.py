import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('chk', Path(__file__).resolve().parents[1] / 'research/bugs/check_rebuild_freezes_duration.py')
chk = importlib.util.module_from_spec(spec); spec.loader.exec_module(chk)


def r(t, q=0):
    return '{"refreshed_at": "%s", "quotes": %d, "errors": []}\n' % (t, q)


def test_serial_gap_measured(tmp_path):
    log = tmp_path / 'l.log'
    log.write_text(r('2026-12-10T23:29:00+00:00', 300) + 'list_guard: x\n[{"tag": "list:alt50:all"}]\n' + r('2026-12-11T02:17:00+00:00'))
    assert chk.main(['--log', str(log)]) == 2
    (t, m), = chk.durations(log.read_text().splitlines(True))
    assert round(m) == 168


def test_short_rebuild_ok(tmp_path):
    log = tmp_path / 'l.log'
    log.write_text(r('2026-12-11T07:09:54+00:00', 246) + '[{"tag": "a"}]\n' + r('2026-12-11T07:19:36+00:00'))
    assert chk.main(['--log', str(log)]) == 0


def test_patched_stamps_preferred(tmp_path):
    log = tmp_path / 'l.log'
    log.write_text('rebuild_freezes start 2026-12-11T10:00:00-08:00\n' + r('2026-12-11T18:01:00+00:00') + 'rebuild_freezes end 2026-12-11T10:30:00-08:00\n')
    ((_, m),) = chk.durations(log.read_text().splitlines(True))
    assert m == 30
