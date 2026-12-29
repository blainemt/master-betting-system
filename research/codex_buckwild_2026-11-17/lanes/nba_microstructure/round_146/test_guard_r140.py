import datetime as dt
import multiprocessing as mp
import os
from pathlib import Path
import tempfile
import unittest

import guard_r140 as g

DAY = dt.date(2026, 12, 2)
HERE = Path(__file__).resolve().parent
scanner = g.load_module(g.LANE / 'round_143' / 'check_r140_duplicates.py', 'guard_scan_tests')


def stay_in_guard(directory, entered, release, queue):
    def slow_run(day, today, destination):
        entered.set()
        if not release.wait(10):
            raise TimeoutError('test release not signaled')
        return 'first succeeded'
    try:
        queue.put(g.guard(DAY, DAY, directory, directory, scanner.scan, slow_run))
    except Exception as exc:
        queue.put(type(exc).__name__)


def crash_in_guard(directory):
    def die(*args, **kwargs):
        os._exit(23)
    g.guard(DAY, DAY, directory, directory, scanner.scan, die)


class GuardTests(unittest.TestCase):
    def setUp(self):
        # Preserve all synthetic files, as required; no cleanup or deletion.
        self.path = Path(tempfile.mkdtemp(prefix='synthetic_guard_', dir=HERE))

    def run_guard(self, run=None, day=DAY, today=DAY):
        return g.guard(day, today, self.path, self.path, scanner.scan,
                       run or (lambda day, today, destination: 'ok'))

    def test_competing_process_is_locked_out(self):
        ctx = mp.get_context('fork')
        entered, release, queue = ctx.Event(), ctx.Event(), ctx.Queue()
        first = ctx.Process(target=stay_in_guard, args=(self.path, entered, release, queue))
        first.start()
        self.assertTrue(entered.wait(5))
        try:
            with self.assertRaises(BlockingIOError):
                self.run_guard()
        finally:
            release.set()
            first.join(10)
        self.assertEqual(first.exitcode, 0)
        self.assertEqual(queue.get(timeout=2), 'first succeeded')
        with self.assertRaises(FileExistsError):
            self.run_guard()

    def test_failed_capture_cannot_be_retried(self):
        def fail(*args, **kwargs):
            raise RuntimeError('simulated failed capture')
        with self.assertRaises(RuntimeError):
            self.run_guard(run=fail)
        self.assertTrue((self.path / 'guard_attempt_2026-12-02.json').exists())
        with self.assertRaises(FileExistsError):
            self.run_guard()

    def test_process_crash_preserves_attempt(self):
        proc = mp.get_context('fork').Process(target=crash_in_guard, args=(self.path,))
        proc.start()
        proc.join(10)
        self.assertEqual(proc.exitcode, 23)
        self.assertTrue((self.path / 'guard_attempt_2026-12-02.json').exists())
        with self.assertRaises(FileExistsError):
            self.run_guard()

    def test_existing_cross_round_reservation(self):
        (self.path / 'round_42').mkdir()
        (self.path / 'round_42' / 'r140_2026-12-02').mkdir()
        with self.assertRaises(FileExistsError):
            self.run_guard()
        self.assertFalse((self.path / 'guard_attempt_2026-12-02.json').exists())

    def test_existing_original_capture(self):
        (self.path / 'round_140').mkdir()
        (self.path / 'round_140' / 'capture_2026-12-02.json.gz').touch()
        with self.assertRaises(FileExistsError):
            self.run_guard()

    def test_invalid_and_noncurrent_dates_fail_before_io(self):
        for day, today in [(dt.date(2026, 12, 1), dt.date(2026, 12, 1)),
                           (dt.date(2026, 12, 15), dt.date(2026, 12, 15)),
                           (DAY, dt.date(2026, 12, 3))]:
            with self.assertRaises(ValueError):
                self.run_guard(day=day, today=today)
        self.assertEqual(list(self.path.iterdir()), [])

    def test_scanner_failure_prevents_capture(self):
        def fail_scan(*args, **kwargs):
            raise OSError('simulated inaccessible directory')
        with self.assertRaises(OSError):
            g.guard(DAY, DAY, self.path, self.path, fail_scan,
                    lambda *args, **kwargs: self.fail('capture called'))
        self.assertFalse((self.path / 'guard_attempt_2026-12-02.json').exists())

    def test_existing_symlink_marker_fails_closed(self):
        (self.path / 'guard_attempt_2026-12-02.json').symlink_to('nonexistent')
        with self.assertRaises(FileExistsError):
            self.run_guard()


if __name__ == '__main__':
    unittest.main()
