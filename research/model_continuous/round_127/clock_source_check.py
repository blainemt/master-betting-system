#!/usr/bin/env python3
"""Inventory saved candidate clock/ask sources, without reading settlements."""
import json
from pathlib import Path
root=Path('research/live_snipe')
snap=json.loads((root/'c5/box_snapshot.json').read_text())['MEMPOR']
shadow=root/'shadow_nights'
# Metadata only: exclude market rows, ticket receipts, and all outcomes.
nfl=json.loads((root/'nov29_live500x/espn_live.json').read_text())
fetch=(root/'c5/fetch.py').read_text()
select=(root/'c5/select.py').read_text()
pull=(root/'nov29_live500x/pull.py').read_text()
espn=(root/'nov29_live500x/espn.py').read_text()
out={
 'c5_nba_snapshot_fields':sorted(snap),
 'c5_snapshot_has_embedded_wall_clock':any(k in snap for k in ('ts','ts_pt','timestamp','fetched_at','captured_at')),
 'c5_quote_fetch_writes_per_observation_time':any(k in fetch for k in ('fetched_at','captured_at','timestamp')),
 'c5_source_has_synthetic_ask_fallback':"ask=round(pm,4)" in select,
 'shadow_nights_directory_exists':shadow.exists(),
 'shadow_nights_files':sum(1 for p in shadow.glob('*/*') if p.is_file()) if shadow.exists() else 0,
 'nfl_snapshot_root_fields':sorted(nfl),
 'nfl_snapshot_has_capture_time':bool(nfl.get('ts_pt')),
 'nfl_clock_source_builds_play_counts':any(k in espn for k in ('plays','playByPlay','play_count')),
 'nfl_quote_writer_saves_observation_time':any(k in pull for k in ('fetched_at','captured_at','timestamp','datetime.now')),
 'n_new_scored_snapshots':0,'n_new_synchronized_asks':0,
 'limitations':'Scope is C5, the local shadow-nights archive, and nov29_live500x source scripts/snapshot metadata; no exhaustive repository census. The NFL snapshot was timestamped but its code saves no remaining play counts and the quote collector saves no observation-time wrapper. C5 lacks embedded receipt times and its candidate code can replace illiquid asks with a model value; neither source establishes the frozen join. No ticket settlement opened.'}
Path('research/model_continuous/round_127/clock_source_check.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
