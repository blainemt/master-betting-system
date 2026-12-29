#!/usr/bin/env python3
"""BUG-037 check: how long scripts.rebuild_freezes blocks scripts/kalshi_refresh_loop.sh.

The loop runs refresh -> rebuild_freezes serially, so while a rebuild runs no
candidate-points or budget-60 Kalshi refresh happens. Reads only the tail of
data/kalshi_refresh_loop.log (one file, no recursion). A rebuild's duration is
the gap between the full-refresh line before its result line and the next
refresh line. Exit 2 if any rebuild in the last --hours took > --max-min.
Also handles the patched loop's 'rebuild_freezes start/end' stamps.
"""
import argparse, json, sys
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

LOG = Path(__file__).resolve().parents[2] / 'data' / 'kalshi_refresh_loop.log'


def durations(lines):
    ts, out, start = [], [], None
    for line in lines:
        if line.startswith('{"refreshed_at"'):
            try:
                ts.append((datetime.fromisoformat(json.loads(line)['refreshed_at']), 'r'))
            except Exception:
                continue
        elif line.startswith('[{"tag"'):
            ts.append((None, 'res'))
        elif line.startswith('rebuild_freezes start '):
            start = datetime.fromisoformat(line.split()[2])
        elif line.startswith('rebuild_freezes end ') and start:
            out.append((start, (datetime.fromisoformat(line.split()[2]) - start).total_seconds() / 60))
            start = None
    if out:
        return out
    for i, (_, k) in enumerate(ts):
        if k != 'res':
            continue
        j = i - 1
        while j >= 0 and ts[j][1] != 'r':
            j -= 1
        n = i + 1
        while n < len(ts) and ts[n][1] != 'r':
            n += 1
        if j >= 0 and n < len(ts):
            out.append((ts[j][0], (ts[n][0] - ts[j][0]).total_seconds() / 60))
    # one rebuild prints one result line per date (today and tomorrow)
    return list(dict(out).items())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--log', default=str(LOG))
    ap.add_argument('--hours', type=float, default=24)
    ap.add_argument('--max-min', type=float, default=20)
    ap.add_argument('--tail', type=int, default=30000)
    a = ap.parse_args(argv)
    with open(a.log, errors='replace') as f:
        lines = deque(f, maxlen=a.tail)
    ds = durations(lines)
    if not ds:
        print('no rebuild runs found'); return 0
    cutoff = ds[-1][0] - timedelta(hours=a.hours)
    recent = [(t, m) for t, m in ds if t >= cutoff]
    pt = timezone(timedelta(hours=-8))
    long = [(t.astimezone(pt).strftime('%m-%d %H:%M PT'), round(m, 1)) for t, m in recent if m > a.max_min]
    ms = sorted(m for _, m in recent)
    print(json.dumps(dict(runs=len(recent), median_min=round(ms[len(ms) // 2], 1), max_min=round(ms[-1], 1), over_limit=long)))
    return 2 if long else 0


if __name__ == '__main__':
    sys.exit(main())
