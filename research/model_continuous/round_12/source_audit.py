"""Metadata-only audit; no predictions, market values, game features or outcomes."""
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
files = [
    'models/nhl_r2/capture.py',
    'models/lab/snapshots.py',
    'research/offfeed_edges/fc_daily.py',
    'research/offfeed_edges/kalshi_capture.py',
    'research/forecast_custody/2026-11-27_nba_nhl_r384.manifest.json',
]
result = {'audited_utc': datetime.now(timezone.utc).isoformat(), 'files': {}, 'databases': {}}
for f in files:
    result['files'][f] = hashlib.sha256((ROOT / f).read_bytes()).hexdigest()
for filename, tables in {
    'data/lineups.db': ['dfo_lines'],
    'data/snapshots.db': ['goalie_snapshot', 'news_event', 'line_snapshot', 'news_lag'],
    'research/offfeed_edges/data/offfeed.db': ['fc_pages', 'kalshi_ladder'],
}.items():
    path = ROOT / filename
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=5) as c:
        c.execute('PRAGMA query_only=ON')
        item = {'schemas': {}}
        for table in tables:
            row = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
            item['schemas'][table] = row[0] if row else None
        if 'fc_pages' in tables and item['schemas']['fc_pages']:
            count, first, last = c.execute("SELECT count(*), min(received_utc), max(received_utc) FROM fc_pages WHERE source=?", ('nhl_goalies',)).fetchone()
            item['goalie_page_receipts'] = {'count': count, 'first_utc': first, 'last_utc': last}
        result['databases'][filename] = item
out = ROOT / 'research/model_continuous/round_12/source_audit.json'
out.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
