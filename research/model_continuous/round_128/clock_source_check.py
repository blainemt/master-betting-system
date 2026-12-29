#!/usr/bin/env python3
"""Check collector custody from source code only; do not open ticket receipts."""
import datetime as dt
import json
from pathlib import Path

root = Path('research/live_snipe/nov29_live40plus')
pull = (root / 'pull.py').read_text()
espn = (root / 'espn.py').read_text()
build = (root / 'build.py').read_text()
checks = {
    'checked_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
    'scope': 'nov29_live40plus collector source code only; no ticket files or settlements opened',
    'snapshot_batch_timestamp_set_before_network_fetches': espn.index("out={'ts_pt':") < espn.index("sb=J("),
    'snapshot_fetches_scoreboard_and_summary_sequentially': 'sb=J(' in espn and 's=J(' in espn,
    'market_writer_saves_bare_market_array': "json.dump(out,open('mkts.json','w'))" in pull,
    'market_writer_wraps_receipt_time': any(s in pull for s in ('fetched_at', 'captured_at', 'datetime.now', 'timestamp')),
    'candidate_writer_uses_saved_market_and_snapshot_files': "json.load(open('mkts.json'))" in build and "json.load(open('espn_live.json'))" in build,
    'candidate_records_snapshot_or_quote_timestamp': any(s in build for s in ('fetched_at', 'captured_at', 'ts_pt', 'timestamp')),
    'new_scored_snapshots': 0,
    'new_timed_live_ask_comparisons': 0,
    'interpretation': 'The ESPN batch timestamp precedes sequential requests, not a per-game receipt. The market writer adds no observation time and the candidate writer retains no capture timestamp. These source files do not establish a synchronized snapshot/ask join; this is not a census of other sources.'
}
assert checks['snapshot_batch_timestamp_set_before_network_fetches'] and checks['snapshot_fetches_scoreboard_and_summary_sequentially']
assert checks['market_writer_saves_bare_market_array'] and not checks['market_writer_wraps_receipt_time']
assert checks['candidate_writer_uses_saved_market_and_snapshot_files'] and not checks['candidate_records_snapshot_or_quote_timestamp']
Path('research/model_continuous/round_128/clock_source_check.json').write_text(json.dumps(checks, indent=2) + '\n')
print(json.dumps(checks, indent=2))
