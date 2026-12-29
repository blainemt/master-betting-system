#!/usr/bin/env python3
"""One-time paper capture for the existing NCAAB plan, no grades or prices.

Writes an independent, exclusively created snapshot; does not modify a frozen
file. Keep original manager snapshot when determining first forecast per game.
"""
import hashlib
import importlib.util
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / 'research/codex_manager/builds/2026-12-03_ncaab'
OUT = Path(__file__).resolve().parent / 'forecast_dec05.jsonl'
EXPECTED = 'f0b177040fc0b6d943acfe4d6485c373d3002c975bf6e2028ac24f592e8630c3'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    source = BUILD / 'predict.py'
    if sha(source) != EXPECTED:
        raise RuntimeError('Frozen predictor hash mismatch')
    now = datetime.now(timezone.utc)
    if now.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat() != '2026-12-04':
        raise RuntimeError('This one-time capture is for Dec 4 PT only')
    if OUT.exists():
        raise FileExistsError('Snapshot already exists; do not replace')
    schedule = ROOT / 'data/cbb/schedule_2027.parquet'
    before = sha(schedule)
    existing_path = BUILD / 'forward_forecasts.jsonl'
    existing_hash = sha(existing_path)
    existing = {(r['model_id'], str(r['game_id'])) for r in
                (json.loads(line) for line in existing_path.read_text().splitlines())}
    sys.path.insert(0, str(BUILD))
    spec = importlib.util.spec_from_file_location('frozen_ncaab_predict', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows, meta = module.generate('2026-12-05', now)
    if sha(source) != EXPECTED or sha(schedule) != before or sha(existing_path) != existing_hash:
        raise RuntimeError('Input changed during capture; no snapshot written')
    written = datetime.now(timezone.utc)
    selected = []
    seen = set(existing)
    for row in rows:
        key = (row['model_id'], str(row['game_id']))
        if key in seen:
            continue
        if datetime.fromisoformat(row['start_utc'].replace('Z', '+00:00')) <= written:
            continue
        if row['schedule_sha256'] != before or row['prediction_code_sha256'] != EXPECTED:
            raise RuntimeError('Source digest mismatch in forecast')
        row['known_at'] = written.isoformat()
        selected.append(row)
        seen.add(key)
    with OUT.open('x') as f:
        for row in selected:
            f.write(json.dumps(row, sort_keys=True, allow_nan=False) + '\n')
        f.flush()
        os.fsync(f.fileno())
    print(json.dumps({'generated': len(rows), 'saved': len(selected), 'date_pt': '2026-12-05',
                      'captured_at_utc': written.isoformat(), 'schedule_sha256': before,
                      'original_snapshot_sha256': existing_hash, 'output_sha256': sha(OUT),
                      'history_games': meta['history_games']}))

if __name__ == '__main__':
    main()
