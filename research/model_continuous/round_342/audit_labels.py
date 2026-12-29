#!/usr/bin/env python3
"""Post-score quality audit of the frozen substring rule; never changes forecasts."""
import collections,json
from pathlib import Path
D=Path('research/model_continuous/round_342')
rows=[json.loads(s) for s in (D/'rows.jsonl').open()]
gids={h['game_id'] for r in rows for key in ('player_history','opponent_history') for h in r[key]}
types=collections.Counter()
for gid in gids:
 data=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())
 teams={str(c['id']) for c in data['competitors']}
 for e in data['plays']:
  t=str(e.get('t','')).lower();d=str(e.get('x','')).lower()
  if any(w in t for w in ('shot','jumper','layup','dunk','hook','tip shot')) and 'free throw' not in t and 'free throw' not in d and str(e.get('tm')) in teams:
   types[t]+=1
out={'unique_historical_games':len(gids),'matching_identified_team_events':sum(types.values()),'shot_clock_turnovers_in_matching_events':types['shot clock turnover'],'types':dict(sorted(types.items()))}
(D/'label_audit.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='types'},indent=2))
