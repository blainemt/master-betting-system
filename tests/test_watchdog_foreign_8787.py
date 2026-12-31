"""Offline checks for foreign listeners on the app's port 8787."""
import contextlib
import io
import json
import subprocess
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

from scripts import app_watchdog as watchdog

APP_BODY = "<!doctype html><html><head><title>Home · Master Betting</title></head>".encode()
APP = ["python3", "app.py"]
ADE = ["/home/box/.daex/bin/ade", "--role", "cto", "serve", "--port", "8787", "--no-sync"]


class ForeignListenerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.proc = self.root / "proc"
        self.proc.mkdir()
        self.log = self.root / "logs" / "app_watchdog.log"
        self.alert = self.root / "ops" / "app_watchdog.alert.json"

    def run_main(self, responses, command=APP, *, listener=True, hidden=False,
                 read_error=False, ss_error=False):
        if command is not None:
            directory = self.proc / "1234"
            directory.mkdir(exist_ok=True)
            (directory / "cmdline").write_bytes(
                b"\0".join(arg.encode() for arg in command) + b"\0")

        def http(*args, **kwargs):
            item = responses.pop(0) if len(responses) > 1 else responses[0]
            if isinstance(item, Exception):
                raise item
            status, body = item if isinstance(item, tuple) else (item, APP_BODY)
            if status != 200:
                raise urllib.error.HTTPError(watchdog.URL, status, "error", {}, io.BytesIO(b""))
            response = MagicMock()
            response.__enter__.return_value = response
            response.status = 200
            response.geturl.return_value = watchdog.URL
            response.read.return_value = body[:2048]
            return response

        ss = "State Recv-Q Send-Q Local Address:Port Peer Address:Port Process\n"
        ss += 'LISTEN 0 5 127.0.0.1:8788 0.0.0.0:* users:(("other",pid=999,fd=3))\n'
        ss += 'LISTEN 0 5 127.0.0.1:18787 0.0.0.0:* users:(("other",pid=998,fd=3))\n'
        if listener:
            ss += "LISTEN 0 5 [::]:8787 [::]:*"
            if not hidden:
                ss += ' users:(("server",pid=1234,fd=3))'
            ss += "\n"

        original_read = Path.read_bytes

        def read_bytes(path):
            if read_error and path == self.proc / "1234" / "cmdline":
                raise PermissionError("denied")
            return original_read(path)

        stderr = io.StringIO()
        with contextlib.ExitStack() as stack:
            for name, value in (("PROC", self.proc), ("LOG", self.log), ("ALERT", self.alert)):
                stack.enter_context(patch.object(watchdog, name, value))
            self.http = stack.enter_context(
                patch.object(watchdog.urllib.request, "urlopen", side_effect=http))
            ss_kwargs = ({"side_effect": PermissionError("denied")} if ss_error else
                         {"return_value": subprocess.CompletedProcess([], 0, stdout=ss, stderr="")})
            self.ss = stack.enter_context(patch.object(watchdog.subprocess, "run", **ss_kwargs))
            stack.enter_context(patch.object(Path, "read_bytes", read_bytes))
            stack.enter_context(patch.object(watchdog.time, "sleep"))
            self.stop = stack.enter_context(patch.object(watchdog, "stop_app", return_value=True))
            self.start = stack.enter_context(patch.object(watchdog, "start_app"))
            self.recorded = stack.enter_context(patch.object(watchdog, "recorded_pid", return_value=None))
            self.kill = stack.enter_context(patch.object(watchdog.os, "kill"))
            self.popen = stack.enter_context(patch.object(watchdog.subprocess, "Popen"))
            stack.enter_context(contextlib.redirect_stderr(stderr))
            rc = watchdog.main()
        self.stderr = stderr.getvalue()
        return rc

    def assert_no_recovery(self):
        self.stop.assert_not_called()
        self.start.assert_not_called()
        self.kill.assert_not_called()
        self.popen.assert_not_called()

    def assert_alert(self, pid=1234, command=ADE):
        alert = json.loads(self.alert.read_text())
        self.assertEqual(alert["status"], "foreign_listener")
        self.assertEqual(alert["rc"], 1)
        self.assertEqual(alert["port"], 8787)
        self.assertEqual(alert["pid"], pid)
        self.assertEqual(alert["cmdline"], " ".join(command) if command is not None else None)
        self.assertEqual(json.loads(self.log.read_text().splitlines()[-1]), alert)
        self.assertIn('"status": "foreign_listener"', self.stderr)
        return alert

    def test_healthy_app_unchanged(self):
        self.assertEqual(self.run_main([200], APP), 0)
        self.http.assert_called_once_with("http://127.0.0.1:8787/", timeout=10)
        self.assertEqual(self.ss.call_args.args[0], ["ss", "-ltnp"])
        self.assertEqual(self.stderr, "")
        self.assertFalse(self.log.exists())
        self.assertFalse(self.alert.exists())
        self.recorded.assert_not_called()
        self.assert_no_recovery()

    def test_http_426_from_ade(self):
        self.assertEqual(self.run_main([426], ADE), 1)
        self.assertEqual(self.assert_alert()["http_status"], 426)
        self.assert_no_recovery()

    def test_http_200_from_ade(self):
        self.assertEqual(self.run_main([200], ADE), 1)
        self.assert_alert()
        self.assert_no_recovery()

    def test_http_426_with_app_command_does_not_stop_it(self):
        self.assertEqual(self.run_main([426], APP), 1)
        self.assert_alert(command=APP)
        self.recorded.assert_not_called()
        self.assert_no_recovery()

    def test_200_without_app_signature(self):
        self.assertEqual(self.run_main([(200, b"<html>DAEX</html>")], ADE, hidden=True), 1)
        self.assert_alert(pid=None, command=None)
        self.assert_no_recovery()

    def test_permission_errors_fall_back_to_http(self):
        self.assertEqual(self.run_main([200], APP, read_error=True, ss_error=True), 0)
        self.assertFalse(self.alert.exists())
        self.assertEqual(self.run_main([200], APP, read_error=True), 0)
        self.assertFalse(self.alert.exists())
        self.assertEqual(self.run_main([426], ADE, read_error=True), 1)
        self.assert_alert(command=None)
        self.assertEqual(self.run_main([426], ADE, ss_error=True), 1)
        self.assert_alert(pid=None, command=None)
        self.assert_no_recovery()

    def test_proc_fallback_identifies_hidden_listener(self):
        net = self.proc / "net"
        net.mkdir()
        header = "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
        (net / "tcp").write_text(
            header + f"   0: 00000000:{8787:04X} 00000000:0000 0A 00000000:00000000 "
            "00:00000000 00000000     0        0 55555 1\n")
        fd = self.proc / "1234" / "fd"
        fd.mkdir(parents=True)
        (fd / "3").symlink_to("socket:[55555]")
        self.assertEqual(self.run_main([426], ADE, hidden=True), 1)
        self.assert_alert()
        self.assert_no_recovery()

    def test_down_app_keeps_existing_recovery(self):
        refused = urllib.error.URLError(ConnectionRefusedError(111, "refused"))
        self.assertEqual(self.run_main([refused], None, listener=False), 0)
        self.start.assert_called_once_with()
        self.stop.assert_not_called()
        self.assertFalse(self.alert.exists())
        self.assertFalse(self.log.exists())

    def test_transient_failure_then_healthy(self):
        self.assertEqual(self.run_main([503, 200], APP), 0)
        self.assertEqual(self.http.call_count, 2)
        self.assertFalse(self.alert.exists())
        self.assert_no_recovery()

    def test_app_http_error_is_reported_and_keeps_recovery(self):
        self.assertEqual(self.run_main([500], APP), 1)
        self.assertEqual(self.assert_alert(command=APP)["http_status"], 500)
        self.start.assert_called_once_with()

    def test_log_write_failure_still_reports(self):
        self.log.mkdir(parents=True)
        self.assertEqual(self.run_main([426], ADE), 1)
        self.assertEqual(json.loads(self.alert.read_text())["status"], "foreign_listener")
        self.assertIn('"status": "foreign_listener"', self.stderr)
        self.assert_no_recovery()

    def test_listener_command_matching(self):
        for args in (APP, ["/usr/bin/python3", "/workspace/master-betting/app.py"],
                     ["python3", "-u", "app.py"]):
            self.assertTrue(watchdog._is_app_command(args), args)
        for args in (ADE, ["ade", "serve", "app.py"], ["python3", "other.py", "app.py"],
                     ["python3", "-c", "app.py"]):
            self.assertFalse(watchdog._is_app_command(args), args)


if __name__ == "__main__":
    unittest.main()
