#!/usr/bin/env python3
"""Outcome-blind, bounded metadata audit; does not access quotes or target grades."""
import hashlib
import json
from pathlib import Path
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]

def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

pbp = ROOT / 'research/quirky_edges/data/nba_games_pbp.parquet'
pf = pq.ParquetFile(pbp)
season = pq.read_table(pbp, columns=['season']).to_pandas().season.value_counts().sort_index().to_dict()
manifest_path = ROOT / 'research/forecast_custody/2026-11-27_nba_nhl_r384.manifest.json'
m = json.loads(manifest_path.read_text())
ledger = ROOT / m['ledger']
player_files = {str(y): (ROOT / f'research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50/game_logs_{y}-{str(y+1)[-2:]}.parquet').is_file() for y in range(2021, 2026)}
result = {
    'pbp': {'path': str(pbp.relative_to(ROOT)), 'sha256': digest(pbp), 'columns': pf.schema_arrow.names,
            'season_rows': {str(k): int(v) for k,v in season.items()}},
    'player_log_files_exist': player_files,
    'custody_manifest': {'path': str(manifest_path.relative_to(ROOT)), 'sha256': digest(manifest_path),
                         'ledger_sha256_matches': digest(ledger) == m['ledger_sha256'],
                         'created_utc': m['created_utc'], 'limitations': m['limitations']},
}
out = Path(__file__).with_name('source_audit.json')
out.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))
