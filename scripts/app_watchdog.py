"""One-shot app recovery. Called under ensure_running.sh's launcher lock."""
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
PIDFILE = ROOT / 'data/app.pid'
URL = 'http://127.0.0.1:8787/'
LOG = ROOT / 'data/logs/app_watchdog.log'
ALERT = ROOT / 'data/ops/app_watchdog.alert.json'
PROC = Path('/proc')
APP_SIGNATURE = "<title>Home · Master Betting</title>".encode("utf-8")

# Enable additional detection only for the scheduled command-line entry point.
_capture = False
_probe = {}
_foreign_detected = False


def healthy():
    global _probe
    _probe = {}
    try:
        with urllib.request.urlopen('http://127.0.0.1:8787/', timeout=10) as response:
            status = response.status
            if _capture:
                _probe['http_status'] = status
                if status == 200:
                    try:
                        final_url = response.geturl()
                        if final_url and final_url != URL:
                            _probe['redirected_to'] = final_url
                        body = response.read(2048)
                        _probe['app_signature'] = APP_SIGNATURE in body
                    except Exception as exc:
                        _probe['body_error'] = str(exc)
            return status == 200
    except urllib.error.HTTPError as exc:
        if _capture:
            _probe['http_status'] = exc.code
            try:
                exc.close()
            except Exception:
                pass
        return False
    except Exception as exc:
        if _capture:
            reason = exc.reason if isinstance(exc, urllib.error.URLError) else exc
            if isinstance(reason, http.client.BadStatusLine):
                _probe['invalid_http'] = True
        return False


def _is_app_command(args):
    if not args:
        return False
    executable = os.path.basename(args[0])
    if executable == 'app.py':
        return True
    if not re.fullmatch(r'python(?:[23](?:\.\d+)*)?', executable):
        return False
    i = 1
    while i < len(args):
        arg = args[i]
        if arg in ('-X', '-W'):
            i += 2
            continue
        if arg in ('-c', '-m'):
            return False
        if arg == '--':
            i += 1
            break
        if arg.startswith('-'):
            i += 1
            continue
        break
    return i < len(args) and os.path.basename(args[i]) == 'app.py'


def _proc_listener_pids():
    """Best-effort fallback when ss or its process details are unavailable."""
    inodes = set()
    for name in ('tcp', 'tcp6'):
        try:
            lines = (PROC / 'net' / name).read_text().splitlines()[1:]
        except OSError:
            continue
        for line in lines:
            fields = line.split()
            try:
                if fields[3] == '0A' and int(fields[1].rsplit(':', 1)[1], 16) == 8787:
                    inodes.add(f'socket:[{fields[9]}]')
            except (IndexError, ValueError):
                continue
    pids = []
    if not inodes:
        return pids
    try:
        processes = list(PROC.iterdir())
    except OSError:
        return pids
    for proc in processes:
        if not proc.name.isdigit():
            continue
        try:
            for fd in (proc / 'fd').iterdir():
                try:
                    target = os.readlink(fd)
                except OSError:
                    continue
                if target in inodes:
                    pids.append(int(proc.name))
                    break
        except OSError:
            continue
    return pids


def listening_processes():
    pids = []
    fallback = False
    try:
        result = subprocess.run(['ss', '-ltnp'], capture_output=True, text=True,
                                timeout=3, check=True)
        for line in result.stdout.splitlines():
            parts = line.split()
            if len(parts) > 1 and parts[1] == 'LISTEN':
                parts = parts[1:]  # some ss versions include the Netid column
            if len(parts) < 5 or parts[0] != 'LISTEN':
                continue
            local = parts[3]
            if local.rsplit(':', 1)[-1] != '8787':
                continue
            found = [int(pid) for pid in re.findall(r'\bpid=(\d+)', line)]
            if not found:
                fallback = True
            pids.extend(found)
    except (OSError, subprocess.SubprocessError, ValueError):
        fallback = True
    if fallback:
        try:
            pids.extend(_proc_listener_pids())
        except (OSError, ValueError):
            pass
    listeners = []
    for pid in dict.fromkeys(pids):
        args = []
        try:
            raw = (PROC / str(pid) / 'cmdline').read_bytes()
            args = [os.fsdecode(arg) for arg in raw.split(b'\0') if arg]
        except OSError:
            pass
        listeners.append(dict(pid=pid, cmdline=' '.join(args) or None,
                              is_app=_is_app_command(args) if args else None))
    return listeners


def report_foreign_listener():
    """Record an abnormal listener. Return True if it is confirmed foreign."""
    global _foreign_detected
    listeners = listening_processes()
    foreign = [item for item in listeners if item['is_app'] is False]
    known_app = bool(listeners) and all(item['is_app'] is True for item in listeners)
    status = _probe.get('http_status')
    reasons = []
    confirmed = bool(foreign)
    if foreign:
        reasons.append('listening process is not app.py')
    if status is not None and status != 200:
        reasons.append(f'HTTP {status}')
    if status == 426:
        confirmed = True
    if _probe.get('redirected_to'):
        reasons.append('redirected to ' + _probe['redirected_to'])
        confirmed = True
    if status == 200 and _probe.get('app_signature') is False:
        reasons.append('response does not match app.py')
        confirmed = True
    if _probe.get('invalid_http'):
        reasons.append('response is not HTTP')
        confirmed = not known_app
    if not reasons:
        return False

    selected = (foreign or listeners or [dict(pid=None, cmdline=None)])[0]
    alert = dict(checked_at=datetime.now(timezone.utc).isoformat(),
                 status='foreign_listener', rc=1, port=8787,
                 http_status=status, pid=selected['pid'], cmdline=selected['cmdline'],
                 listeners=[dict(pid=item['pid'], cmdline=item['cmdline']) for item in listeners],
                 reasons=reasons, action='alert only; no restart or signal by detection')
    _foreign_detected = True
    line = json.dumps(alert, ensure_ascii=True)
    print(line, file=sys.stderr, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open('a') as log:
            log.write(line + '\n')
    except OSError as exc:
        print(f'App watchdog could not write log: {exc}', file=sys.stderr)
    temp = None
    try:
        ALERT.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile('w', dir=ALERT.parent, delete=False) as out:
            temp = out.name
            json.dump(alert, out, indent=2)
            out.write('\n')
        os.replace(temp, ALERT)
    except OSError as exc:
        print(f'App watchdog could not write alert: {exc}', file=sys.stderr)
        if temp:
            try:
                os.unlink(temp)
            except OSError:
                pass
    return confirmed


def _safe_report_foreign_listener():
    try:
        return report_foreign_listener()
    except Exception as exc:
        global _foreign_detected
        _foreign_detected = True
        print(f'App watchdog listener detection failed: {exc}', file=sys.stderr)
        return True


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
        if _capture:
            _safe_report_foreign_listener()
        return
    time.sleep(2)
    ok = healthy()
    if _capture and _safe_report_foreign_listener():
        # Confirmed foreign listener: alert only; never stop or start anything.
        return
    if ok:
        return
    pid = recorded_pid()
    if pid is not None:
        print('App failed 2 consecutive HTTP checks; sending SIGTERM.', file=sys.stderr)
        if not stop_app(pid):
            return
    start_app()


def main():
    global _capture, _foreign_detected
    _capture = True
    _foreign_detected = False
    try:
        ensure_app()
    except (OSError, RuntimeError) as exc:
        print(f'App watchdog failed: {exc}', file=sys.stderr)
        return 1
    finally:
        _capture = False
    return 1 if _foreign_detected else 0


if __name__ == '__main__':
    sys.exit(main())
