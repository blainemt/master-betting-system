"""Metadata-only audit; no outcomes, quotes, weather values, or database writes."""
import hashlib
import json
import math
import sqlite3
from pathlib import Path

import pyarrow.parquet as pq

root = Path(__file__).resolve().parents[3]
paths = [
    'research/offfeed_edges/wind_capture.py',
    'research/offfeed_edges/w1h_backtest.py',
    'research/offfeed_edges/data/w1h_wind.parquet',
    'research/forecast_custody/2026-11-27_nba_nhl_r384.manifest.json',
]
hashes = {}
for name in paths:
    h = hashlib.sha256()
    with (root / name).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    hashes[name] = h.hexdigest()
conn = sqlite3.connect((root / 'research/offfeed_edges/data/offfeed.db').as_uri() + '?mode=ro', uri=True)
try:
    cols = [r[1] for r in conn.execute('PRAGMA table_info(wind_forecast)')]
finally:
    conn.close()
# Three hourly directions near north and a north-south field axis.
angles = [350.0, 10.0, 10.0]
arithmetic = sum(angles) / len(angles)
vector = math.degrees(math.atan2(sum(math.sin(math.radians(a)) for a in angles),
                                 sum(math.cos(math.radians(a)) for a in angles))) % 360
result = {
    'scope': 'source schemas and code; no forecast, quote, or outcome values inspected',
    'source_sha256': hashes,
    'historical_wind_parquet_columns': pq.ParquetFile(root / paths[2]).schema_arrow.names,
    'live_wind_table_columns': cols,
    'direction_average_example_degrees': {'input': angles, 'arithmetic': round(arithmetic, 6), 'circular': round(vector, 6), 'crosswind_fraction_arithmetic': round(abs(math.sin(math.radians(arithmetic))), 6), 'crosswind_fraction_circular': round(abs(math.sin(math.radians(vector))), 6)},
}
assert result['historical_wind_parquet_columns'] == ['gid', 'w24', 'wshort']
assert abs(vector - 3.363727) < 1e-5
assert result['direction_average_example_degrees']['crosswind_fraction_arithmetic'] > 0.8
assert result['direction_average_example_degrees']['crosswind_fraction_circular'] < 0.1
out = root / 'research/model_continuous/round_9/source_audit.json'
out.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))
