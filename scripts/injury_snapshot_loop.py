#!/usr/bin/env python3
"""24/7 injury snapshot refresher for mandatory_model_gate (6h MAX_INJURY_AGE_H).

Every INTERVAL seconds (default 2h):
  1. runs research/availability/auto_pass.py (ESPN nba/nhl/ncaab injuries + official NBA editions)
  2. fetches ESPN nfl + college-football injuries into the same snapshots/<date>/<sport>_inj_<HHMM>PT.json
Single-instance via flock. Append-only; never touches DBs.
Usage: scripts/injury_snapshot_loop.py [--once]
"""
import datetime, fcntl, os, subprocess, sys, time, urllib.request
from zoneinfo import ZoneInfo

ROOT = '/workspace/master-betting'
AV = os.path.join(ROOT, 'research', 'availability')
LOG = os.path.join(ROOT, 'data', 'logs', 'injury_snapshot_loop.log')
LOCK = os.path.join(ROOT, 'data', 'injury_snapshot_loop.lock')
INTERVAL = int(os.environ.get('INJURY_REFRESH_SECONDS', '7200'))
PT = ZoneInfo('America/Los_Angeles')
EXTRA = [('football/nfl', 'nfl'), ('football/college-football', 'ncaaf')]


def log(msg):
    with open(LOG, 'a') as f:
        f.write(datetime.datetime.now(PT).strftime('%Y-%m-%d %H:%M:%S %Z') + ' ' + msg + '\n')


def fetch_extra():
    now = datetime.datetime.now(PT)
    d = os.path.join(AV, 'snapshots', now.strftime('%Y-%m-%d'))
    os.makedirs(d, exist_ok=True)
    for sp, n in EXTRA:
        url = 'https://site.api.espn.com/apis/site/v2/sports/%s/injuries' % sp
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; injury-recheck/1.0)'})
            data = urllib.request.urlopen(req, timeout=30).read()
        except Exception as e:
            log('extra %s fetch failed: %r' % (n, e))
            continue
        if not data:
            log('extra %s empty' % n)
            continue
        dest = os.path.join(d, '%s_inj_%sPT.json' % (n, now.strftime('%H%M')))
        tmp = dest + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(data)
        os.replace(tmp, dest)
        log('extra %s ok bytes=%d -> %s' % (n, len(data), os.path.relpath(dest, ROOT)))


def one_pass():
    try:
        r = subprocess.run([sys.executable, 'auto_pass.py'], cwd=AV, capture_output=True, text=True, timeout=600)
        log('auto_pass rc=%d tail=%s' % (r.returncode, ' | '.join((r.stdout or r.stderr).strip().splitlines()[-2:])[:300]))
    except Exception as e:
        log('auto_pass failed: %r' % e)
    fetch_extra()


def main():
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    lk = open(LOCK, 'a')
    try:
        fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print('another injury_snapshot_loop holds the lock; exiting')
        return 0
    if '--once' in sys.argv:
        one_pass()
        return 0
    log('loop start pid=%d interval=%ds' % (os.getpid(), INTERVAL))
    while True:
        one_pass()
        time.sleep(INTERVAL)


if __name__ == '__main__':
    sys.exit(main())
