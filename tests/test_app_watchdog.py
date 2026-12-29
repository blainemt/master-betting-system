"""Offline watchdog checks: no HTTP, application imports, or production signals."""
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import app_watchdog as watchdog


class RecoveryTests(unittest.TestCase):
    def run_checks(self, checks, pid=123, stopped=True):
        with patch.object(watchdog, 'healthy', side_effect=checks), \
             patch.object(watchdog.time, 'sleep'), \
             patch.object(watchdog, 'recorded_pid', return_value=pid), \
             patch.object(watchdog, 'stop_app', return_value=stopped) as stop, \
             patch.object(watchdog, 'start_app') as start:
            watchdog.ensure_app()
            return stop.call_count, start.call_count

    def test_launcher_checks_loop_even_when_app_watchdog_fails(self):
        # Run the real shell launcher in a disposable checkout with inert workers.
        import os
        import shutil
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'scripts').mkdir()
            (root / 'bin').mkdir()
            shutil.copy(watchdog.ROOT / 'scripts/ensure_running.sh', root / 'scripts')
            for name, body in {
                'python3': '#!/bin/sh\nexit 7\n',
                'nohup': '#!/bin/sh\nprintf "%s\\n" "$*" >> "$LAUNCH_RECEIPT"\n',
            }.items():
                executable = root / 'bin' / name
                executable.write_text(body)
                executable.chmod(0o755)
            receipt = root / 'launched'
            env = dict(os.environ, PATH=str(root / 'bin') + ':' + os.environ['PATH'],
                       RECORDER='0', KALSHI_REFRESH_LOOP='1', LAUNCH_RECEIPT=str(receipt))
            result = subprocess.run(['bash', 'scripts/ensure_running.sh'], cwd=root,
                                    env=env, capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 7)
            # The detached mock can finish just after its launcher exits.
            import time
            for _ in range(100):
                if (receipt.exists() and 'scripts/kalshi_refresh_loop.sh' in receipt.read_text()
                        and 'research/ops/watchdog.py' in receipt.read_text()):
                    break
                time.sleep(.01)
            self.assertIn('scripts/kalshi_refresh_loop.sh', receipt.read_text())
            self.assertIn('research/ops/watchdog.py --loop', receipt.read_text())

    def test_healthy_and_transient_failure_do_not_restart(self):
        self.assertEqual(self.run_checks([True]), (0, 0))
        self.assertEqual(self.run_checks([False, True]), (0, 0))

    def test_wedged_app_restarts_after_exit(self):
        self.assertEqual(self.run_checks([False, False]), (1, 1))

    def test_refused_or_timed_out_stop_never_starts_duplicate(self):
        self.assertEqual(self.run_checks([False, False], stopped=False), (1, 0))

    def test_missing_process_starts(self):
        self.assertEqual(self.run_checks([False, False], pid=None), (0, 1))

    def test_unrelated_pid_is_not_signalled(self):
        with patch.object(watchdog.os, 'pidfd_open', return_value=42), \
             patch.object(watchdog, 'is_repo_app', return_value=False), \
             patch.object(watchdog.signal, 'pidfd_send_signal') as send, \
             patch.object(watchdog.os, 'close'):
            self.assertFalse(watchdog.stop_app(123))
            send.assert_not_called()

    def test_timeout_never_escalates(self):
        with patch.object(watchdog.os, 'pidfd_open', return_value=42), \
             patch.object(watchdog, 'is_repo_app', return_value=True), \
             patch.object(watchdog.signal, 'pidfd_send_signal') as send, \
             patch.object(watchdog.select, 'select', return_value=([], [], [])), \
             patch.object(watchdog.os, 'close'):
            self.assertFalse(watchdog.stop_app(123, timeout=0))
            send.assert_called_once_with(42, signal.SIGTERM)

    def test_invalid_pidfile_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            pidfile = Path(directory) / 'app.pid'
            for value in ('0', '-1', 'garbage'):
                pidfile.write_text(value)
                with patch.object(watchdog, 'PIDFILE', pidfile):
                    with self.assertRaises(RuntimeError):
                        watchdog.recorded_pid()

    @unittest.skipUnless(hasattr(watchdog.os, 'pidfd_open'), 'Linux pidfd required')
    def test_real_pidfd_terminates_only_disposable_child(self):
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
        try:
            self.assertFalse(watchdog.is_repo_app(child.pid))
            with patch.object(watchdog, 'is_repo_app', return_value=True):
                self.assertTrue(watchdog.stop_app(child.pid, timeout=3))
            self.assertEqual(child.wait(timeout=3), -signal.SIGTERM)
        finally:
            if child.poll() is None:
                child.kill()
            child.wait()


if __name__ == '__main__':
    unittest.main()
