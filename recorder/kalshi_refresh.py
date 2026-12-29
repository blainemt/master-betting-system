"""Bounded public Kalshi refresh for today and tomorrow's Pacific-time slates."""
import argparse
import fcntl
import json
import os
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path
from .http import Client
from .sources import Sources
from .storage import ROOT, connect
from .schedule import LOCAL, utc
from .run import isolated

ORIGIN = 'https://api.elections.kalshi.com'


def lock_path():
    return Path(os.environ.get('MB_DATA_DIR', ROOT / 'data')) / 'kalshi_refresh.lock'


def backoff_until(c):
    row = c.execute('SELECT blocked_until FROM http_backoff WHERE origin=?', (ORIGIN,)).fetchone()
    if row and row[0] > time.time():
        return datetime.fromtimestamp(row[0], LOCAL).strftime('%b %-d %-I:%M %p PT')


def today_games(leagues=('nba', 'nhl', 'nfl'), days=2):
    import app
    now = datetime.now(timezone.utc)
    with app.db() as c:
        return [dict(r) for r in c.execute('SELECT * FROM events')
                if r['league'] in leagues and now <= utc(r['start_utc']) and 0 <= (utc(r['start_utc']).astimezone(LOCAL).date() - now.astimezone(LOCAL).date()).days < days]


def refresh(leagues=('nba', 'nhl', 'nfl'), budget=60, candidate_points=False):
    if candidate_points:
        leagues = ('nhl',)
    leagues = tuple(lg for lg in leagues if lg in ('nba', 'nhl', 'nfl'))
    p = lock_path(); p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {'skipped': 'Kalshi refresh already running'}
        c = connect()
        try:
            until = backoff_until(c)
            if until:
                return {'skipped': 'kalshi backoff until ' + until}
            now = datetime.now(timezone.utc)
            games = today_games(leagues)
            if not games:
                return {'skipped': 'no upcoming games', 'quotes': 0}
            client = Client(limit=budget, backoff=c)
            slot = 'kalshi-refresh:' + now.isoformat()
            floor = c.execute('SELECT coalesce(max(id),0) FROM raw_blob').fetchone()[0]
            for lg in leagues:
                if backoff_until(c): break
                src = Sources(c, client, now, slot)
                src.today_only = True
                slate = [g for g in games if g['league'] == lg]
                if not slate:
                    continue
                if candidate_points:
                    from .kalshi_alt import capture
                    pull = lambda: capture(src, lg, slate, only_series=('KXNHLPTS',), min_interval=120)
                else:
                    pull = lambda: src.kalshi(lg, slate)
                isolated(c, 'Kalshi', lg, '', slot, pull, now)
            # Replay only this pull's public receipts through the app's quote writer.
            import app
            from .kalshi_alt import parse_market, match_event, SERIES
            n = 0
            with app.db() as master:
                for receipt in c.execute('SELECT * FROM raw_blob WHERE id>? AND source IN (?,?)', (floor, 'Kalshi', 'Kalshi ladders')):
                    body = zlib.decompress(receipt['body'])
                    rid = master.execute('INSERT INTO receipts(source_url,fetched_at,sha256,bytes) VALUES(?,?,?,?)',
                        (receipt['url'], receipt['fetched_at'], receipt['sha256'], len(body))).lastrowid
                    lg = receipt['league']
                    for ke in json.loads(body).get('events', []):
                        event = match_event(ke, [g for g in games if g['league'] == lg])
                        if not event: continue
                        series = ke.get('event_ticker', '').split('-')[0]
                        for m in ke.get('markets', []):
                            if m.get('status') not in ('active', 'open'): continue
                            row = parse_market(m, series) if series in SERIES.get(lg, {}) else None
                            if row and row['player']:
                                for sel, ask in (('over', row['yes_ask']), ('under', row['no_ask'])):
                                    app.add_quote(master, event['event_id'], lg, 'Kalshi', row['market'], sel, row['line'], ask, receipt['fetched_at'], event['start_utc'], rid, row['player']); n += ask is not None
                for q in c.execute("SELECT * FROM line_snapshot WHERE slot=? AND source='Kalshi'", (slot,)):
                    event = next((g for g in games if g['event_id'] == q['event_id']), None)
                    if not event: continue
                    receipt = master.execute('SELECT id FROM receipts WHERE fetched_at=? ORDER BY id DESC LIMIT 1', (q['fetched_at'],)).fetchone()
                    app.add_quote(master, q['event_id'], q['league'], 'Kalshi', q['market'], q['selection'], q['line'], app.implied(q['price']), q['fetched_at'], event['start_utc'], receipt[0] if receipt else None); n += 1
            errors = [r[0] for r in c.execute("SELECT error FROM snapshot_run WHERE slot=? AND status='error'", (slot,))]
            until = backoff_until(c)
            if until: return {'skipped': 'kalshi backoff until ' + until, 'quotes': n}
            return {'refreshed_at': datetime.now(timezone.utc).isoformat(), 'quotes': n, 'errors': errors}
        finally:
            c.close()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--leagues', default='nba,nhl,nfl')
    ap.add_argument('--budget', type=int, default=60)
    ap.add_argument('--candidate-points', action='store_true', help='NHL points only; shared 120s throttle, public receipts')
    args = ap.parse_args()
    print(json.dumps(refresh(tuple(args.leagues.split(',')), budget=args.budget, candidate_points=args.candidate_points)))


if __name__ == '__main__': main()
