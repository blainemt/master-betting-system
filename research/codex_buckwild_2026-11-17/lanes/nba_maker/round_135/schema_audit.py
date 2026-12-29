#!/usr/bin/env python3
"""Inspect only selected SQLite schema metadata; never read market observations."""
import json
import sqlite3
from pathlib import Path

root = Path(__file__).resolve().parents[5]
targets = {
    'data/snapshots.db': ['event_snapshot', 'injury_snapshot', 'news_event', 'kalshi_ladder_snapshot'],
    'data/master.db': ['events', 'quotes'],
}
results = {}
for relative, names in targets.items():
    uri = (root / relative).as_uri() + '?mode=ro'
    con = sqlite3.connect(uri, uri=True, timeout=2)
    try:
        con.execute('PRAGMA query_only=ON')
        tables = {}
        for name in names:
            row = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()
            tables[name] = row[0] if row else None
        results[relative] = tables
    finally:
        con.close()
print(json.dumps(results, indent=2, sort_keys=True))
