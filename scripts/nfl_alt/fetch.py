"""Fetch settled Kalshi NFL spread/total ladder candles around T-2h and T-60m (PREREG_NFL_ALT_DIST.md).

Public endpoints only, through recorder.http.Client (shared 2 s Kalshi reservation + http_backoff).
Route 1: GET /series/{S}/events/{E}/candlesticks (one request per event, live tier).
Route 2 (archived markets): GET /historical/markets/{T}/candlesticks per market, only for events
in the fixed pre-registered subset (see PREREG addendum). Raw responses cached in data/raw/nfl_alt/.
No outcome analysis here.
"""
import fcntl
import argparse, csv, json, os, random, sqlite3, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from recorder.http import Client
from recorder.storage import connect as snapshot_connect
from recorder.kalshi_refresh import backoff_until

BASE = 'https://api.elections.kalshi.com/trade-api/v2'
ET = ZoneInfo('America/New_York')
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
ALIAS = {'JAC': 'JAX', 'LAR': 'LA', 'WSH': 'WAS'}


def kickoffs(data):
    out = {}
    for r in csv.DictReader(open(data / 'raw/nfl_games.csv')):
        if r['gameday'] >= '2025-08-01' and r['gametime']:
            st = datetime.fromisoformat(f"{r['gameday']}T{r['gametime']}").replace(tzinfo=ET)
            out[(r['gameday'], r['away_team'] + r['home_team'])] = (st, r)
    return out


def match(event, ko):
    """KXNFLSPREAD-25DEC27BALGB -> (kickoff, nflverse row). Ticker date is the ET game date."""
    code = event.split('-')[1]
    day = f'20{code[:2]}-{MON[code[2:5]]:02d}-{code[5:7]}'
    teams = code[7:]
    for k in (teams, *[teams.replace(a, b) for a, b in ALIAS.items() if a in teams]):
        if (day, k) in ko:
            return ko[(day, k)]
    return None


def events(data):
    pm = sqlite3.connect(f'file:{data}/pm.db?mode=ro', uri=True, timeout=60)
    now = datetime.now(timezone.utc).isoformat()
    ev = {}
    for e, t, close in pm.execute("SELECT event_id,market_id,close_time FROM pm_markets WHERE venue='kalshi' AND (event_id LIKE 'KXNFLSPREAD-%' OR event_id LIKE 'KXNFLTOTAL-%') AND close_time<?", (now,)):
        ev.setdefault(e, []).append(t)
    return ev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data-dir', default=os.environ.get('MB_DATA_DIR', str(ROOT / 'data')))
    ap.add_argument('--max-requests', type=int, default=3000)
    ap.add_argument('--subset-games', type=int, default=60)
    a = ap.parse_args()
    data = Path(a.data_dir); raw = data / 'raw/nfl_alt'; raw.mkdir(parents=True, exist_ok=True)
    log = open(raw / 'fetch.log', 'a')
    def say(*x):
        print(datetime.now().isoformat(timespec='seconds'), *x, file=log, flush=True)
    ko = kickoffs(data)
    evs = events(data)
    games = {}
    for e in sorted(evs):
        m = match(e, ko)
        if m:
            games.setdefault(m[1]['game_id'], []).append((e, m[0]))
    say('events', len(evs), 'matched games', len(games))
    # Fixed subset for archived per-market route (frozen before any pull): seed 20261021.
    gids = sorted(games)
    subset = set(random.Random(20261021).sample(gids, min(a.subset_games, len(gids))))
    (raw / 'subset.json').write_text(json.dumps(sorted(subset)))
    client = Client(limit=a.max_requests, backoff=snapshot_connect(data / 'snapshots.db'))
    def request(url):
        # Each batch yields to the interactive list refresh; never hold it while sleeping.
        with (data / 'kalshi_refresh.lock').open('a') as lock:
            while True:
                if backoff_until(client.backoff):
                    raise RuntimeError('source on HTTP backoff')
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    time.sleep(60)
            if backoff_until(client.backoff):
                raise RuntimeError('source on HTTP backoff')
            return client.json(url)
    order = sorted(gids, key=lambda g: (g not in subset, g))
    for gid in order:
        for e, st in games[gid]:
            out = raw / f'{e}.json'
            if out.exists():
                continue
            s0 = int((st - timedelta(hours=2, minutes=15)).timestamp()); s1 = int((st - timedelta(minutes=50)).timestamp())
            series = e.split('-')[0]
            body = None
            try:
                body = request(f'{BASE}/series/{series}/events/{e}/candlesticks?' + urlencode(dict(start_ts=s0, end_ts=s1, period_interval=1)))
                n = sum(len(c) for c in body.get('market_candlesticks') or [])
            except HTTPError as err:
                n = 0; say('event route', e, 'HTTP', err.code)
                if err.code == 429:
                    say('429 -> shared Retry-After backoff (default 5m); stopping'); return
            except RuntimeError as err:
                say('stop:', err); return
            if n:
                out.write_text(json.dumps(dict(route='event', start_utc=st.isoformat(), body=body)))
                say('event ok', e, n); continue
            if gid not in subset:
                (raw / f'{e}.empty').write_text('event route returned no candles'); continue
            per = {}
            for t in sorted(evs[e]):
                try:
                    per[t] = request(f'{BASE}/historical/markets/{t}/candlesticks?' + urlencode(dict(start_ts=s0, end_ts=s1, period_interval=1)))
                except HTTPError as err:
                    per[t] = dict(error=err.code)
                    if err.code == 429:
                        say('429 -> shared Retry-After backoff (default 5m); stopping'); out.with_suffix('.partial').write_text(json.dumps(per)); return
                except RuntimeError as err:
                    say('stop:', err); out.with_suffix('.partial').write_text(json.dumps(per)); return
            out.write_text(json.dumps(dict(route='historical-market', start_utc=st.isoformat(), body=per)))
            say('historical ok', e, len(per))
    say('done')


if __name__ == '__main__':
    main()
