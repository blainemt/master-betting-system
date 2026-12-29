#!/usr/bin/env python3
"""Compare existing captured paper candidates with checked final event IDs, without scoring outcomes."""
import collections, datetime as dt, gzip, json
from pathlib import Path
base=Path('research/model_continuous/round_53')
schedule=json.loads((base/'schedule_check.json').read_text())
with gzip.open('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz','rt') as f: paper=json.load(f)
finals={x['id']:x for r in schedule['rows'] for x in r.get('started',[]) if x['completed']}
counts=collections.Counter(str(x['event_id']) for x in paper['candidates_included'])
result={'audited_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'paper_freeze_pt':paper['frozen_at_pt'],'checked_final_games':[{'id':k,'name':v['name'],'start':v['scheduled_start'],'candidate_sides':counts[k]} for k,v in finals.items()], 'already_scored_event_id':'401892823','additional_paper_candidate_sides_in_checked_finals':sum(counts[k] for k in finals if k!='401892823'),'schedule_errors':[{ 'league':r['league'],'error':r['error']} for r in schedule['rows'] if 'error' in r],'scope':'included candidate sides, not every offered market or every source; prior round 47 ticket audit is separate'}
(base/'audit.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
