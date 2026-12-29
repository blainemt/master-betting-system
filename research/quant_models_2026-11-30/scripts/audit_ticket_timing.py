import json
from collections import Counter
from pathlib import Path
from datetime import datetime
j=json.loads(Path('research/quant_models_2026-11-30/results/kelly.json').read_text())
ids={t['id'] for t in j['tickets'] if t['part']=='eval'}; counts=Counter()
with open('data/real_kalshi_combos.jsonl') as f:
 for line in f:
  x=json.loads(line)
  if x.get('id') not in ids: continue
  counts['placements']+=1; counts['in_game_flag_true']+=int(bool(x.get('in_game')))
  for leg in json.loads(Path(x['legs_file']).read_text()):
   counts['legs']+=1
   try:
    placement=datetime.fromisoformat(x['placed_at'].replace('Z','+00:00'))
    start=datetime.fromisoformat(leg['start_utc'].replace('Z','+00:00'))
    counts['placement_before_start']+=int(placement<start)
    counts['placement_at_or_after_start']+=int(placement>=start)
   except (ValueError,KeyError,TypeError): counts['unparseable_time']+=1
   for key in ['source_fetched_at','fetched_at','start_utc','tip_pt','ask_now','price','p','model_p','raw_p','game','event_id']:
    if leg.get(key) is not None: counts[key]+=1
j['eval']['timing_audit']={'counts':dict(counts),'limitation':'The leg files do not provide individual quote capture timestamps. Ticket placement precedes all recorded starts; the filled ticket price and placement are timed, but leg ask snapshots are not independently timestamped.'}
Path('research/quant_models_2026-11-30/results/kelly.json').write_text(json.dumps(j,indent=2,allow_nan=False)+'\n')
print(dict(counts))
