#!/usr/bin/env python3
import csv, datetime, gzip, hashlib, json, math
from pathlib import Path

root = Path('research/model_continuous')
source = root / 'round_158/corrected_rows.csv.gz'
hashfile = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
n = 0
games = set()
brier = logloss = 0.0
with gzip.open(source, 'rt', newline='') as f:
    for row in csv.DictReader(f):
        y = int(row['y'])
        assert y in (0, 1)
        pi, pc = float(row['p_ignore']), float(row['p_clock'])
        assert 0 <= pi <= 1 and 0 <= pc <= 1
        brier += (pc-y)**2 - (pi-y)**2
        def loss(p):
            p = max(0.001, min(0.999, p))
            return -y*math.log(p)-(1-y)*math.log1p(-p)
        logloss += loss(pc)-loss(pi)
        games.add(row['gid'])
        n += 1
assert n > 0
schedules = {}
for label, path in {
    'NCAAB Dec 1': Path('data/cbb/scoreboard_20261201.json'),
    'NCAAB Dec 2': Path('data/cbb/scoreboard_20261202.json'),
    'NBA Dec 1': Path('data/_guardian_backfill/2026-11-30_allsports/scoreboards/nba/20261201.json'),
    'NBA Dec 2': Path('data/_guardian_backfill/2026-11-30_allsports/scoreboards/nba/20261202.json'),
}.items():
    data=json.loads(path.read_text())
    events=data['events']
    event=min(events, key=lambda e: e['date'])
    schedules[label]={'path':str(path),'sha256':hashfile(path),'n_events':len(events),'earliest_utc':event['date'],'id':event['id'],'name':event.get('name')}
output = {'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'historical_clock_replay':{'source':str(source),'sha256':hashfile(source),'snapshots':n,'games':len(games),'timed_live_asks':0,'brier_clock_minus_ignore':brier/n,'logloss_clock_minus_ignore':logloss/n},
          'schedule_cache':schedules,
          'current_6_grades_sha256':hashfile(Path('research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6/grades.jsonl'))}
(root/'round_222/check.json').write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps(output,indent=2))
