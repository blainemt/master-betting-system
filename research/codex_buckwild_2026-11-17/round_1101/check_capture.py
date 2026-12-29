#!/usr/bin/env python3
"""Check frozen R803 dependency custody and run existing synthetic tests; no network."""
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent.parent
repo = root.parent.parent
spread = root / 'round_790' / 'capture.py'
selector = root / 'round_223' / 'selector.py'
pilot = root / 'round_803' / 'receipt_pilot_2026-12-01.json.gz'
sha = lambda b: hashlib.sha256(b).hexdigest()
receipt = json.loads(gzip.decompress(pilot.read_bytes()))
relative = str(spread.relative_to(repo))
frozen = subprocess.check_output(['git', 'show', '4d65a714f:' + relative], cwd=repo)
head = subprocess.check_output(['git', 'show', 'HEAD:' + relative], cwd=repo)
checks = {
    'spread_matches_frozen_head_and_excluded_pilot': sha(spread.read_bytes()) == sha(frozen) == sha(head) == receipt['spread_sha256'],
    'selector_matches_excluded_pilot': sha(selector.read_bytes()) == receipt['selector_sha256'],
}
if not all(checks.values()):
    raise SystemExit('FAIL: ' + json.dumps(checks, sort_keys=True))
test = subprocess.run([sys.executable, '-B', str(root / 'round_803' / 'test_capture.py')], cwd=repo, capture_output=True, text=True, check=True)
print(json.dumps({'checks': checks, 'spread_sha256': sha(frozen), 'selector_sha256': sha(selector.read_bytes()), 'synthetic_test': test.stdout.strip(), 'network_calls': 0}, indent=2, sort_keys=True))
