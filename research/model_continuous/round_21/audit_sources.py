#!/usr/bin/env python3
"""Outcome-blind source and custody audit. Reads schedule fields, never scores/prices."""
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).with_name('source_audit.json')

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''):
            h.update(b)
    return h.hexdigest()

def relative(p):
    return str(p.relative_to(ROOT))

schedule = ROOT / 'research/historical_trends/raw/nflverse_games.csv'
seal = ROOT / 'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-22/forecasts_frozen/SEAL.json'
payload = json.loads(seal.read_text())
nfl_file, = [f for f in payload['files'] if Path(f['dst']).name.startswith('nfl_')]
local_copy = ROOT / Path(nfl_file['dst']).relative_to(ROOT)
freeze = dt.datetime.fromisoformat(payload['frozen_at_pt'])
with schedule.open(newline='') as f:
    reader = csv.DictReader(f)
    columns = reader.fieldnames
    games = []
    for row in reader:
        if row['season'] != '2026' or row['game_type'] != 'REG' or row['gameday'] != '2026-11-22':
            continue
        if row['gametime']:
            kickoff_et = dt.datetime.fromisoformat(row['gameday'] + 'T' + row['gametime']).replace(tzinfo=ZoneInfo('America/New_York'))
            games.append((row['game_id'], kickoff_et.astimezone(ZoneInfo('America/Los_Angeles'))))
        else:
            games.append((row['game_id'], None))
assert len({g for g,_ in games}) == len(games)
known = [t for _,t in games if t is not None]
result = {
    'scope': 'metadata, source code, schedule identities and kickoff times only; no outcomes or prices scored',
    'schedule': {'path': relative(schedule), 'sha256': digest(schedule),
                 'columns': columns, 'contains_overtime_and_qb_ids': all(x in columns for x in ('overtime','home_qb_id','away_qb_id'))},
    'paper_snapshot': {'seal_path': relative(seal), 'seal_sha256': digest(seal),
                       'freeze_at_pt': payload['frozen_at_pt'], 'nfl_copy': relative(local_copy),
                       'copy_sha256_matches_seal': digest(local_copy) == nfl_file['sha256'],
                       'recorded_games_that_day': len(games), 'with_known_kickoff': len(known),
                       'kickoff_at_or_before_freeze': sum(t <= freeze for t in known),
                       'earliest_kickoff_pt': min(known).isoformat() if known else None},
    'source_paths_sha256': {name: digest(ROOT / name) for name in [
        'research/nfl_factors/FEATURES.md', 'data/raw/nfl_factors/ARCHIVED_TO_DRIVE.md',
        'data/paper_trial_2026-11-06_to_2026-12-05/_build_day_v15.py', 'models/v2/runtime.py',
        'research/codex_buckwild_2026-11-17/lanes/nfl_props/round_43/REPORT.md']},
    'local_nfl_factors_directory_names': sorted(p.name for p in (ROOT / 'data/raw/nfl_factors').iterdir()),
}
assert result['schedule']['contains_overtime_and_qb_ids']
assert result['paper_snapshot']['copy_sha256_matches_seal']
assert len(known) == len(games)
OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))
