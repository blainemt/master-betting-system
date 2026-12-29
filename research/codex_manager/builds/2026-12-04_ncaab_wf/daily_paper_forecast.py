#!/usr/bin/env python3
"""Unattended invocation is intentionally NOT installed; paper-only frozen NCAAB forecasts."""
import argparse
from collections import defaultdict
from datetime import date, datetime, timezone
import fcntl
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SNAPSHOT = HERE / 'games_snapshot.parquet'
STUDY = HERE / 'study.py'
FROZEN = HERE / 'forecasts_frozen.jsonl'
STATE = HERE / 'frozen_state.json'
SNAPSHOT_SHA = '0d0127529f1acb4052261f4523df99aaebae9658e79dff9f33e7d6a1fea4f026'
STUDY_SHA = '2b0be03d66fce5bebd627547fa0f51f979d7fb827e86b8651af1ff27b6123675'
FROZEN_SHA = '0b0144891b9c8cfe77c77307f5a7ba09e2474fad23cb51b723a9e80d3952976d'
STATE_SHA = '4010b355684e5e7ec9cc5cf4ee323f0abf3b8fdda0ec1b0a6bfd3da6428e6732'
ET = ZoneInfo('America/New_York')
PT = ZoneInfo('America/Los_Angeles')
FREEZE_DAY = date(2026, 12, 4)
FIRST_SLATE = date(2026, 12, 5)
SCHEDULE_COLUMNS = ['game_id', 'season', 'start_utc', 'neutral', 'home_id', 'away_id', 'home_display', 'away_display']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_inputs():
    for path, expected in [(SNAPSHOT, SNAPSHOT_SHA), (STUDY, STUDY_SHA), (FROZEN, FROZEN_SHA), (STATE, STATE_SHA)]:
        if sha(path) != expected:
            raise ValueError(f'frozen input changed: {path}')


def load_state():
    """Load fixed ratings reconstructed once from the immutable training snapshot."""
    data = json.loads(STATE.read_text())
    r = defaultdict(lambda: 1500., {int(k): v for k, v in data['ratings'].items()})
    elo = defaultdict(lambda: 1500., {int(k): v for k, v in data['plain_elo'].items()})
    last = {int(k): date.fromisoformat(v) for k, v in data['last_played'].items()}
    return r, elo, last, data['home_wins'], data['games'], data['season']


def day_of(tip):
    return tip.tz_convert(ET).date()


def make_forecast(z, state, created):
    r, elo, last, wins, count, season = state
    if int(z.season) != season:
        raise ValueError('future season needs a separately frozen model')
    tip = pd.Timestamp(z.start_utc)
    day = day_of(tip)
    h, a = int(z.home_id), int(z.away_id)
    hr = min(7, (day-last[h]).days) if h in last else None
    ar = min(7, (day-last[a]).days) if a in last else None
    rest = 0 if hr is None or ar is None else max(-3, min(3, hr-ar))*.5
    home = 0 if z.neutral else 65
    diff = r[h]-r[a]+home+16*rest
    return {'game_id': int(z.game_id), 'season': int(z.season), 'day': str(day),
            'start_utc': tip.isoformat(), 'home': z.home_display, 'away': z.away_display,
            'home_id': h, 'away_id': a, 'neutral': bool(z.neutral),
            'p_model': 1/(1+10**(-diff/400)), 'p_elo': 1/(1+10**(-(elo[h]-elo[a]+home)/400)),
            'p_home_rate': (wins+1)/(count+2), 'mean_margin': diff/16,
            'home_rest_days': hr, 'away_rest_days': ar, 'training_games': count,
            'training_cutoff_utc': '2026-12-04T14:17:31.956776+00:00',
            'created_at': created.isoformat(), 'slate_pt': str(tip.tz_convert(PT).date()),
            'paper_only': True, 'model_id': 'wf_elo_margin_rest_v1_frozen_state',
            'games_snapshot_sha256': SNAPSHOT_SHA, 'study_sha256': STUDY_SHA,
            'rest_note': 'last played dates frozen before 2026-12-04 ET; no forward outcomes'}


def read_captures(path):
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def append_earliest(output, frozen, candidates):
    """Under one lock, copy original frozen rows first, then append novel games."""
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('a+', encoding='utf-8') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        rows = [json.loads(line) for line in f if line.strip()]
        seen = {}
        for row in rows:
            key = int(row['game_id'])
            if key in seen:
                raise ValueError('duplicate game in forward file')
            seen[key] = row
        added = []
        for row in sorted(frozen + candidates, key=lambda x: (x['created_at'], int(x['game_id']))):
            key = int(row['game_id'])
            if datetime.fromisoformat(row['created_at']) >= datetime.fromisoformat(row['start_utc']):
                raise ValueError('capture is not pre-tip')
            if key in seen:
                if datetime.fromisoformat(row['created_at']) < datetime.fromisoformat(seen[key]['created_at']):
                    raise ValueError('existing capture is later than a known frozen capture')
                continue
            seen[key] = row
            added.append(row)
        f.seek(0, 2)
        for row in added:
            f.write(json.dumps(row, sort_keys=True, allow_nan=False)+'\n')
        f.flush()
        return len(added)


def run(slate, schedule, output, now):
    if slate < FIRST_SLATE:
        raise ValueError('only Dec 5, 2026 and later are eligible')
    checked_inputs()
    if output.resolve() in {SNAPSHOT.resolve(), STUDY.resolve(), FROZEN.resolve(), STATE.resolve(), schedule.resolve()}:
        raise ValueError('output must not overwrite an input')
    state = load_state()
    games = pd.read_parquet(schedule, columns=SCHEDULE_COLUMNS)
    games['start_utc'] = pd.to_datetime(games.start_utc, utc=True)
    games = games[games.start_utc.notna()]
    games = games[games.start_utc.dt.tz_convert(PT).dt.date == slate]
    if games.game_id.duplicated().any():
        raise ValueError('duplicate game in schedule')
    candidates = [make_forecast(z, state, now) for z in games.itertuples(index=False) if z.start_utc.to_pydatetime() > now]
    frozen = [x for x in read_captures(FROZEN) if date.fromisoformat(x['slate_pt']) >= FIRST_SLATE]
    return append_earliest(output, frozen, candidates)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slate', required=True, type=date.fromisoformat, help='slate date in Pacific time')
    parser.add_argument('--schedule', type=Path, default=ROOT/'data/cbb/games.parquet')
    parser.add_argument('--output', type=Path, default=HERE/'daily_forward_forecasts.jsonl')
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    print(f'Appended {run(args.slate, args.schedule, args.output, now)} paper forecast(s).')


if __name__ == '__main__':
    main()
