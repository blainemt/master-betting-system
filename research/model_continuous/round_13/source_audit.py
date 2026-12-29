"""Metadata only: no event rows, quotes, settlements, statuses or outcomes."""
import csv
import hashlib
import json
import sqlite3
from pathlib import Path

root = Path(__file__).resolve().parents[3]
here = Path(__file__).resolve().parent
pbp = root / 'research/quirky_edges/raw/pbp'
files = sorted(p.name for p in pbp.glob('cdnnba_*.csv'))
with (pbp / 'cdnnba_2025.csv').open(newline='') as f:
    header = next(csv.reader(f))
manifest_path = root / 'research/forecast_custody/2026-11-27_nba_nhl_r384.manifest.json'
manifest = json.loads(manifest_path.read_text())
con = sqlite3.connect((root / 'data/lineups.db').as_uri() + '?mode=ro', uri=True)
con.execute('PRAGMA query_only=ON')
schema = dict(con.execute("SELECT name,sql FROM sqlite_master WHERE type='table'"))
con.close()
result = {
    'archive_directory': str(pbp.relative_to(root)),
    'archived_pbp_csv_filenames': files,
    'archive_2025_header': header,
    'lineup_schema': schema,
    'forecast_manifest_path': str(manifest_path.relative_to(root)),
    'forecast_manifest_sha256': hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
    'forecast_manifest_limitations': manifest['limitations'],
    'limits': ['Header and filenames do not establish source completeness, vintages, or clock accuracy.',
               'No claim is made about uninspected archives or streams.',
               'No event rows, outcome, target statuses, forecast values or quotes inspected.']
}
(here / 'source_audit.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print('Metadata audit complete')
