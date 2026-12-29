#!/usr/bin/env python3
"""Inspect Nov 29 named ticket leg metadata, without evaluating outcomes."""
import datetime as dt
import glob
import json
from pathlib import Path

files = sorted(glob.glob('data/real_bets/*nov29*json'))
out = []
for path in files:
    data = json.loads(Path(path).read_text())
    legs = data.get('legs', [])
    keys = sorted({k for leg in legs for k in leg
                   if any(s in k.lower() for s in ('time', 'timestamp', 'observed', 'fetched'))})
    games = sorted({str(leg.get('game')) for leg in legs if leg.get('game')})
    out.append({'path': path, 'leg_rows': len(legs), 'games': games,
                'direct_leg_time_keys': keys,
                'legs_with_ingame_check': sum('ingame_check' in leg for leg in legs)})
result = {'checked_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
          'scope': 'only filenames containing lowercase nov29 in data/real_bets; keys do not prove or disprove nested timestamps',
          'files': out}
Path('research/model_continuous/round_50/ticket_metadata.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
