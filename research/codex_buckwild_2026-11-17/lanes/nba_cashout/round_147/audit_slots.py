#!/usr/bin/env python3
"""Presence-only audit of the expired R6 slot calendar; no market or outcomes."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
LANE = HERE.parent
EXPECTED = '8fe6938b5493d4c0e2e6e6682b8d93060aeac5dbad549a7c62b785a44765c1c3'

def checksum(p):
    return sha256(p.read_bytes()).hexdigest()

roots = [LANE / 'round_6', LANE / 'round_9']
checks = []
plans = []
for root in roots:
    manifest_path = root / 'manifest.json'
    manifest = json.loads(manifest_path.read_bytes())
    checks.append({'root': root.name, 'manifest_matches_recorded_hash': checksum(manifest_path) == EXPECTED,
                   'files_match_manifest': {name: checksum(root / name) == h for name, h in manifest.items()}})
    plans.append(json.loads((root / 'plan.json').read_bytes())['slots_utc'])
if plans[0] != plans[1] or len(plans[0]) != 11 or not all(x['manifest_matches_recorded_hash'] and all(x['files_match_manifest'].values()) for x in checks):
    raise SystemExit('Plan or pinned source mismatch; stop without classifying slots')
now = datetime.now(timezone.utc)
slots = []
for i, stamp in enumerate(plans[0]):
    target = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
    slots.append({'slot': i, 'scheduled_utc': stamp, 'window_elapsed': now > target,
                  'receipt_exists_by_root': {r.name: (r / f'slot_{i:02d}.json.gz').exists() for r in roots}})
# Direct files only: do not descend into fixture directories or open other studies.
other_paths = sorted(str(p.relative_to(LANE)) for p in LANE.glob('round_*/slot_*.json.gz')
                     if p.parent not in roots)
result = {'audited_utc': now.isoformat(), 'checks': checks, 'slots': slots,
          'other_slot_named_paths_uninspected': other_paths,
          'scope': 'Presence only, two original observer roots and direct slot-named files; no receipt contents or economic outcomes.'}
with (HERE / 'slot_audit.json').open('x') as out:
    json.dump(result, out, indent=2, sort_keys=True)
    out.write('\n')
print(json.dumps(result, indent=2, sort_keys=True))
