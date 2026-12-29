"""data/x_news.db: separate file so the recorder's snapshots.db write lock is never contended."""
import hashlib
import json
import os
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS x_poll(id INTEGER PRIMARY KEY, polled_at TEXT, query_tag TEXT, n INTEGER, newest_created TEXT,
  file_sha TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS x_post(post_id TEXT PRIMARY KEY, author_id TEXT, handle TEXT, sport TEXT, role TEXT,
  created_at TEXT, text TEXT, url TEXT, first_observed_at TEXT, first_poll_id INTEGER);
-- Clean L4 event table (MODEL_V2 pregame opportunity layer). One row per (post, player, status);
-- first_report_at = earliest post (any tracked account) for the same sport/player/status on the same game day.
CREATE TABLE IF NOT EXISTS x_news_event(id INTEGER PRIMARY KEY, post_id TEXT, handle TEXT, sport TEXT, event_id TEXT,
  team TEXT, player TEXT, kind TEXT, new_status TEXT, created_at TEXT, first_observed_at TEXT, parse_rule TEXT,
  segment TEXT, is_first_report INTEGER, payload_hash TEXT UNIQUE);
CREATE INDEX IF NOT EXISTS x_news_event_time ON x_news_event(created_at, sport, player);
"""


def path():
    return Path(os.environ.get('MB_DATA_DIR', Path(__file__).resolve().parents[2] / 'data')) / 'x_news.db'


def connect(p=None):
    c = sqlite3.connect(str(p or path()), timeout=30)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


def payload_hash(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()
