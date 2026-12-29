#!/usr/bin/env python3
"""Capture Dec 16 or 17 forecasts under the existing frozen NCAAB paper plan."""
import hashlib
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / 'research/codex_manager/builds/2026-12-03_ncaab'
DAY = sys.argv[1] if len(sys.argv) == 2 else ''
if DAY not in ('16', '17'):
    raise SystemExit('Specify 16 or 17')
OUT = Path(__file__).resolve().parent / f'forecast_dec{DAY}.jsonl'
PREDICT_HASH = 'f0b177040fc0b6d943acfe4d6485c373d3002c975bf6e2028ac24f592e8630c3'
PRIOR = [BUILD / 'forward_forecasts.jsonl', *[
    ROOT / f'research/codex_buckwild_2026-11-17/round_{rnd}/forecast_dec{day}.jsonl'
    for rnd, day in ((1487, '05'), (1488, '06'), (1489, '07'), (1490, '08'), (1493, '09'), (1494, '10'), (1495, '12'), (1496, '11'), (1497, '13'), (1498, '14'), (1502, '15'))
]]
if DAY == '17':
    PRIOR.append(Path(__file__).resolve().parent / 'forecast_dec16.jsonl')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat() != '2026-12-04':
        raise RuntimeError('This capture is authorized only on Dec 4 PT')
    if OUT.exists():
        raise FileExistsError('Snapshot exists; do not replace it')
    source = BUILD / 'predict.py'
    if sha(source) != PREDICT_HASH:
        raise RuntimeError('Frozen predictor hash mismatch')
    schedule = ROOT / 'data/cbb/schedule_2027.parquet'
    guarded = [source, schedule, *PRIOR]
    before = {str(p): sha(p) for p in guarded}
    seen = {(row['model_id'], str(row['game_id'])) for path in PRIOR
            for row in (json.loads(line) for line in path.read_text().splitlines())}
    sys.path.insert(0, str(BUILD))
    spec = importlib.util.spec_from_file_location('frozen_ncaab_predict', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows, meta = module.generate(f'2026-12-{DAY}', datetime.now(timezone.utc))
    if any(sha(p) != before[str(p)] for p in guarded):
        raise RuntimeError('Input changed during capture; no snapshot written')
    written = datetime.now(timezone.utc)
    selected = []
    for row in rows:
        key = (row['model_id'], str(row['game_id']))
        if key in seen or datetime.fromisoformat(row['start_utc'].replace('Z', '+00:00')) <= written:
            continue
        if row['schedule_sha256'] != before[str(schedule)] or row['prediction_code_sha256'] != PREDICT_HASH:
            raise RuntimeError('Source digest mismatch')
        row['known_at'] = written.isoformat()
        selected.append(row)
        seen.add(key)
    with OUT.open('x') as f:
        for row in selected:
            f.write(json.dumps(row, sort_keys=True, allow_nan=False) + '\n')
        f.flush()
        os.fsync(f.fileno())
    print(json.dumps({'date_pt': f'2026-12-{DAY}', 'generated': len(rows), 'saved': len(selected),
                      'captured_at_utc': written.isoformat(), 'schedule_sha256': before[str(schedule)],
                      'prior_snapshot_sha256': {str(p.relative_to(ROOT)): before[str(p)] for p in PRIOR},
                      'output_sha256': sha(OUT), 'history_games': meta['history_games']}))


if __name__ == '__main__':
    main()
