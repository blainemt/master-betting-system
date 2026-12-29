#!/usr/bin/env python3
"""Exercise unmodified R140 main with a fake clock, roster and network; no I/O to venue."""
import contextlib
import datetime as dt
import gzip
import importlib.util
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'round_140' / 'observe.py'
spec = importlib.util.spec_from_file_location('r140_observer', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
roster = {'roster': [{'ticker': f'combo-{i:02}', 'legs': [{'ticker': f'leg-{i:02}-a'}, {'ticker': f'leg-{i:02}-b'}]} for i in range(28)]}
roster_bytes = json.dumps(roster).encode()

class StoreFile:
    def __init__(self): self.data = None
    def __enter__(self): self.buffer = io.BytesIO(); return self.buffer
    def __exit__(self, *args): self.data = self.buffer.getvalue(); self.buffer.close()

class PathFake:
    def __init__(self, name='root'): self.name = name
    def __truediv__(self, name): return PathFake(name)
    def exists(self): return False
    def read_text(self): return roster_bytes.decode()
    def read_bytes(self): return roster_bytes
    def open(self, mode):
        assert self.name == 'capture_slot.json.gz' and mode == 'xb'
        return out

class Executor:
    def __init__(self, max_workers): assert max_workers == 2
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def map(self, fn, tasks): return map(fn, tasks)

clock = m.SLOT
fetch_calls = 0
out = StoreFile()
def now(): return clock
def fetch(task):
    global clock, fetch_calls
    start = clock
    clock += dt.timedelta(seconds=0.4)
    fetch_calls += 1
    return {'ticker': task[0], 'endpoint': task[1] or 'market', 'start': start.isoformat(), 'end': clock.isoformat(), 'http_status': 200}
m.R = PathFake()
m.now = now
m.fetch = fetch
m.concurrent.futures.ThreadPoolExecutor = Executor

def run(instant):
    global clock, fetch_calls, out
    clock, fetch_calls, out = instant, 0, StoreFile()
    old_argv = sys.argv
    sys.argv = ['observe.py', 'slot']
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            try: m.main(); exit_message = None
            except SystemExit as e: exit_message = str(e)
    finally: sys.argv = old_argv
    data = json.loads(gzip.decompress(out.data)) if out.data else None
    return exit_message, data, fetch_calls

error, early, count = run(m.SLOT - dt.timedelta(microseconds=1))
assert error == 'slot too early, no requests' and early is None and count == 0
error, late, count = run(m.SLOT + dt.timedelta(seconds=10, microseconds=1))
assert error is None and late['status'] == 'missed' and not late['frames'] and count == 0
error, sample, count = run(m.SLOT)
assert error is None and sample['status'] == 'complete' and len(sample['frames']) == 28 and count == 168
firsts = [(dt.datetime.fromisoformat(f['reads'][0]['start']) - m.SLOT).total_seconds() for f in sample['frames']]
spans = [f['skew_s'] for f in sample['frames']]
assert sum(x <= 10 for x in firsts) == 5
assert firsts[-1] == 64.8 and max(spans) == 2.4
print(json.dumps({'early_refused_no_requests': True, 'late_marked_missed_no_requests': True,
                  'synthetic_requests': count, 'observer_status': sample['status'],
                  'frames': len(firsts), 'frames_start_within_10s': sum(x <= 10 for x in firsts),
                  'last_frame_start_seconds': firsts[-1], 'max_frame_span_seconds': max(spans),
                  'assumption': 'serial fake executor, 0.4 seconds per synthetic request; not a live speed estimate',
                  'venue_requests': 0}, indent=2))
