"""Append-only SQLite audit storage; all times are UTC ISO strings."""
import hashlib
import json
import os
import sqlite3
import zlib
from pathlib import Path
from sqlite_support import writable
ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = {
 'kalshi_offer_capture': 'source TEXT, league TEXT, series TEXT, batch_id TEXT, phase TEXT, payload_json TEXT, fetched_at TEXT, slot TEXT',
 'kalshi_offer_page': 'source TEXT, league TEXT, series TEXT, batch_id TEXT, page_index INTEGER, side_count INTEGER, payload_json TEXT, body BLOB, fetched_at TEXT, slot TEXT',
 'kalshi_ladder_snapshot': 'source TEXT, league TEXT, event_id TEXT, start_utc TEXT, series TEXT, ticker TEXT, kalshi_event TEXT, market TEXT, player TEXT, player_norm TEXT, line REAL, threshold REAL, floor_strike REAL, yes_bid REAL, yes_ask REAL, no_bid REAL, no_ask REAL, yes_bid_size REAL, yes_ask_size REAL, no_bid_size REAL, no_ask_size REAL, last_price REAL, raw_json TEXT, fetched_at TEXT, slot TEXT',
 'news_event': 'sport TEXT, event_id TEXT, team TEXT, player TEXT, kind TEXT, old_status TEXT, new_status TEXT, source TEXT, first_seen_at TEXT, prev_seen_at TEXT',
 'news_lag': 'news_event_id INTEGER, book TEXT, player TEXT, market TEXT, selection TEXT, as_of TEXT, pre_quote_at TEXT, first_move_at TEXT, seconds REAL, line_move REAL, prob_move REAL, payload TEXT',
 'snapshot_run': 'league TEXT, event_id TEXT, slot TEXT, started_at TEXT, finished_at TEXT, status TEXT, source TEXT, error TEXT, rows_added INTEGER',
 'event_snapshot': 'source TEXT, league TEXT, event_id TEXT, start_utc TEXT, home TEXT, away TEXT, home_abbr TEXT, away_abbr TEXT, fetched_at TEXT, slot TEXT',
 'line_snapshot': 'source TEXT, league TEXT, event_id TEXT, market TEXT, player TEXT, selection TEXT, line REAL, price REAL, fetched_at TEXT, source_updated_at TEXT, slot TEXT',
 'injury_snapshot': 'source TEXT, league TEXT, team TEXT, player TEXT, status TEXT, detail TEXT, report_time TEXT, fetched_at TEXT, slot TEXT',
 'goalie_snapshot': 'source TEXT, league TEXT, event_id TEXT, team TEXT, goalie TEXT, status TEXT CHECK(status IN (\'confirmed\',\'probable\',\'unknown\')), backup INTEGER, fetched_at TEXT, slot TEXT',
 'lineup_snapshot': 'source TEXT, league TEXT, event_id TEXT, team TEXT, player TEXT, starter INTEGER, status TEXT, fetched_at TEXT, slot TEXT',
 'raw_blob': 'source TEXT, league TEXT, url TEXT, body BLOB, sha256 TEXT, fetched_at TEXT, slot TEXT',
}
def path(): return Path(os.environ.get('MB_SNAPSHOT_DB', Path(os.environ.get('MB_DATA_DIR',ROOT/'data'))/'snapshots.db'))
def connect(filename=None):
    p = str(filename or path())
    if p != ':memory:': Path(p).parent.mkdir(parents=True, exist_ok=True)
    # Each append is atomic and durable before the next HTTP request. Implicit
    # transactions otherwise retain the writer lock even on INSERT OR IGNORE
    # duplicates, blocking other recorder connections during network waits.
    # Callers needing a multi-statement transaction can still BEGIN explicitly.
    c = writable(p, isolation_level=None)
    c.execute('PRAGMA recursive_triggers=ON')
    for table, columns in SCHEMAS.items():
        c.execute(f'CREATE TABLE IF NOT EXISTS {table}(id INTEGER PRIMARY KEY, {columns}, payload_hash TEXT NOT NULL UNIQUE)')
        for action in ('UPDATE','DELETE'):
            c.execute(f"CREATE TRIGGER IF NOT EXISTS immutable_{table}_{action} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'append only'); END")
    if 'status' not in {r[1] for r in c.execute('PRAGMA table_info(lineup_snapshot)')}:
        c.execute('ALTER TABLE lineup_snapshot ADD COLUMN status TEXT')
    c.execute('CREATE TABLE IF NOT EXISTS news_host_request(origin TEXT PRIMARY KEY, requested_at REAL)')
    c.execute('CREATE TABLE IF NOT EXISTS http_backoff(origin TEXT PRIMARY KEY, blocked_until REAL)')
    c.execute('CREATE INDEX IF NOT EXISTS line_event_time ON line_snapshot(league,event_id,fetched_at)')
    c.execute('CREATE INDEX IF NOT EXISTS news_event_time ON news_event(first_seen_at,event_id)')
    c.execute('CREATE TABLE IF NOT EXISTS kalshi_alt_cache(key TEXT PRIMARY KEY,body TEXT,fetched_at TEXT)')
    c.execute('CREATE TABLE IF NOT EXISTS kalshi_alt_series_run(series TEXT PRIMARY KEY,fetched_at TEXT)')
    c.execute('CREATE TABLE IF NOT EXISTS kalshi_alt_freeze(event_id TEXT PRIMARY KEY,run_at TEXT,status TEXT,n INTEGER)')
    c.execute('CREATE INDEX IF NOT EXISTS kalshi_ladder_event_time ON kalshi_ladder_snapshot(event_id,fetched_at,ticker)')
    c.execute('CREATE INDEX IF NOT EXISTS kalshi_offer_page_batch ON kalshi_offer_page(batch_id,page_index)')
    c.execute('CREATE INDEX IF NOT EXISTS kalshi_offer_capture_batch ON kalshi_offer_capture(batch_id,phase)')
    c.commit(); return c

def insert(c, table, **row):
    if table not in SCHEMAS: raise ValueError(table)
    # Capture/report timestamps are metadata, not identity. Slot remains part of identity.
    content = {k:v for k,v in row.items() if k not in (('fetched_at',) if table=='snapshot_run' else ('fetched_at','started_at','finished_at'))}
    if isinstance(content.get('body'), bytes): content['body'] = hashlib.sha256(content['body']).hexdigest()
    row['payload_hash'] = hashlib.sha256(json.dumps(content, sort_keys=True, default=str).encode()).hexdigest()
    keys = ','.join(row)
    cur = c.execute(f"INSERT OR IGNORE INTO {table}({keys}) VALUES({','.join('?' for _ in row)})", tuple(row.values()))
    return cur.rowcount

def raw(c, source, league, url, body, stamp, slot):
    return insert(c,'raw_blob',source=source,league=league,url=url,body=zlib.compress(body),sha256=hashlib.sha256(body).hexdigest(),fetched_at=stamp,slot=slot)
