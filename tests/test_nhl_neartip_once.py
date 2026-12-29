from contextlib import contextmanager

import pytest

from scripts import nhl_neartip_capture as capture
from scripts import nhl_neartip_once as once


@pytest.mark.parametrize('acquired', [False, True])
def test_once_respects_lock_and_forces_single_poll(tmp_path, monkeypatch, capsys, acquired):
    calls = []

    @contextmanager
    def lock():
        yield acquired

    def run_loop(args, pt, recorder_path):
        assert args.once is True
        assert args.date == '2026-10-28'
        assert args.output_dir == tmp_path
        calls.append(args)
        return 0

    monkeypatch.setattr(capture, 'instance_lock', lock)
    monkeypatch.setattr(capture, 'run_loop', run_loop)
    monkeypatch.setattr(capture, 'WAVE', tmp_path)
    monkeypatch.setattr(capture, 'LOG', tmp_path / 'neartip_capture.log')
    assert once.main(['--date', '2026-10-28', '--output-dir', str(tmp_path)]) == 0
    assert len(calls) == int(acquired)
    if not acquired:
        assert 'another neartip process is active; exiting without capture' in capsys.readouterr().out
