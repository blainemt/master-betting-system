"""Database-independent scheduler health. Never restarts a process or places bets."""
import json
import os
import sys
import threading
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_lock = threading.Lock()


def folder():
    return Path(os.environ.get('MB_OPS_DIR', Path(os.environ.get('MB_DATA_DIR', ROOT / 'data')) / 'ops'))


def stamp():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f'.{os.getpid()}.{threading.get_ident()}.tmp')
    with temp.open('w') as f:
        json.dump(value, f, indent=2, default=str)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)


def error(component, stage, exc):
    row = dict(at=stamp(), pid=os.getpid(), component=component, stage=stage,
               error=f'{type(exc).__name__}: {exc}',
               traceback=''.join(traceback.format_exception(exc)))
    # stderr is a fallback even when disk is full or permissions prevent logging.
    print(f'{component} {stage}: {row["error"]}', file=sys.stderr, flush=True)
    try:
        with _lock:
            p = folder() / 'scheduler_errors.jsonl'
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open('a') as f:
                f.write(json.dumps(row) + '\n')
                f.flush()
                os.fsync(f.fileno())
    except Exception as logging_error:
        print(f'filesystem error logging failed: {logging_error}', file=sys.stderr, flush=True)


class Pulse:
    """Completion freshness, not a timer that can hide a hung worker."""
    def __init__(self, component, expected_interval=60):
        self.component = component
        self.state = dict(component=component, pid=os.getpid(),
                          expected_interval_seconds=expected_interval,
                          ticks=0, completed_at=None, last_success_at=None)

    def save(self, **updates):
        self.state.update(updates, updated_at=stamp())
        try:
            write_json(folder() / f'{self.component}.heartbeat.json', self.state)
        except Exception as exc:
            error(self.component, 'heartbeat-write', exc)

    def stage(self, name):
        self.save(stage=name)

    def run(self, fn):
        self.save(status='running', started_at=stamp(), stage='tick')
        try:
            result = fn()
        except Exception as exc:
            error(self.component, self.state.get('stage', 'tick'), exc)
            self.save(status='error', completed_at=stamp(), error=str(exc),
                      ticks=self.state['ticks'] + 1)
            return False, None
        self.save(status='ok', completed_at=stamp(), last_success_at=stamp(), error=None,
                  ticks=self.state['ticks'] + 1, stage='idle')
        return True, result


def loop(component, fn, interval=60):
    pulse = Pulse(component, interval)
    while True:
        started = time.monotonic()
        pulse.run(fn)
        time.sleep(max(1, interval - (time.monotonic() - started)))
