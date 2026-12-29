"""One-shot app recovery. Called under ensure_running.sh's launcher lock."""
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
PIDFILE = ROOT / 'data/app.pid'


def healthy():
    try:
        with urllib.request.urlopen('http://127.0.0.1:8787/', timeout=10) as response:
            return response.status == 200
    except Exception:
        return False


def is_repo_app(pid):
    """Fail closed: only a Python app.py in this checkout may be terminated."""
    try:
        proc = Path('/proc') / str(pid)
        args = (proc / 'cmdline').read_bytes().split(b'\0')
        cwd = (proc / 'cwd').resolve(strict=True)
        return (
            len(args) >= 2
            and Path(os.fsdecode(args[0])).name.startswith('python')
            and (cwd / os.fsdecode(args[1])).resolve() == ROOT / 'app.py'
        )
    except (OSError, ValueError):
        return False


def stop_app(pid, timeout=20):
    # A pidfd pins the process identity: PID reuse cannot redirect SIGTERM.
    try:
        fd = os.pidfd_open(pid)
    except ProcessLookupError:
        return True
    except (OSError, AttributeError):
        print('Cannot safely identify app process; refusing restart.', file=sys.stderr)
        return False
    try:
        if not is_repo_app(pid):
            print('Recorded PID is not this checkout\'s app.py; refusing restart.', file=sys.stderr)
            return False
        try:
            signal.pidfd_send_signal(fd, signal.SIGTERM)
        except ProcessLookupError:
            return True
        if select.select([fd], [], [], timeout)[0]:
            return True
        print('App did not exit within 20s after SIGTERM; refusing duplicate start.', file=sys.stderr)
        return False
    finally:
        os.close(fd)


def recorded_pid():
    try:
        pid = int(PIDFILE.read_text().strip())
        if pid <= 1:
            raise ValueError
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        raise RuntimeError('Invalid app pidfile; refusing restart.') from None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return None
    return pid


def start_app():
    with (ROOT / 'data/logs/app.log').open('ab') as log:
        proc = subprocess.Popen(
            [sys.executable, 'app.py'], cwd=ROOT, stdin=subprocess.DEVNULL,
            stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
            close_fds=True,
        )
    PIDFILE.write_text(f'{proc.pid}\n')


def ensure_app():
    if healthy():
        return
    time.sleep(2)
    if healthy():
        return
    pid = recorded_pid()
    if pid is not None:
        print('App failed 2 consecutive HTTP checks; sending SIGTERM.', file=sys.stderr)
        if not stop_app(pid):
            return
    start_app()


if __name__ == '__main__':
    try:
        ensure_app()
    except (OSError, RuntimeError) as exc:
        print(f'App watchdog failed: {exc}', file=sys.stderr)
        sys.exit(1)
