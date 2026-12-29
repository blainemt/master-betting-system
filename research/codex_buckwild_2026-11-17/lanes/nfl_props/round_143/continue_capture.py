#!/usr/bin/env python3
"""Route the immutable R139 discovery collector into this round; no outcomes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REPO = Path('/workspace/master-betting')
ORIG = HERE.parent / 'round_139'

# Inventory is checked before a network request; unexpected manifests abort.
found = sorted(HERE.parent.glob('round_*/manifests/discovery-*.json'))
if any(path.parent == HERE / 'manifests' for path in found):
    raise SystemExit('Current round already has a discovery manifest; no capture')
if len({path.name for path in found}) != len(found):
    raise SystemExit('Duplicate discovery game manifest; no capture')
for path in found:
    rel = path.relative_to(REPO).as_posix()
    try:
        frozen_manifest = subprocess.check_output(['git', 'show', 'HEAD:' + rel], cwd=REPO, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        raise SystemExit('Uncommitted existing manifest; no capture')
    if path.read_bytes() != frozen_manifest:
        raise SystemExit('Existing manifest differs from committed version; no capture')
FROZEN = 'f4cfe713b'
files = [
    'research/codex_buckwild_2026-11-17/lanes/nfl_props/round_139/capture.py',
    'research/codex_buckwild_2026-11-17/round_62/capture.py',
    'research/codex_buckwild_2026-11-17/round_55/probe.py',
    'research/codex_buckwild_2026-11-17/round_37/watch.py',
]
if len(sys.argv) != 2 or sys.argv[1] != 'discovery':
    raise SystemExit('Only discovery capture is permitted')
checks = {}
for name in files:
    frozen = subprocess.check_output(['git', 'show', f'{FROZEN}:{name}'], cwd=REPO)
    current = (REPO / name).read_bytes()
    checks[name] = {'matches_frozen': current == frozen, 'sha256': hashlib.sha256(current).hexdigest()}
if not all(x['matches_frozen'] for x in checks.values()):
    raise SystemExit('Frozen collector or helper mismatch; no capture')
prereg_name = 'research/codex_buckwild_2026-11-17/lanes/nfl_props/round_139/PREREG.md'
prereg_frozen = subprocess.check_output(['git', 'show', '5149787f4:' + prereg_name], cwd=REPO)
if (REPO / prereg_name).read_bytes() != prereg_frozen:
    raise SystemExit('R139 prereg mismatch; no capture')
checks[prereg_name] = {'matches_frozen': True, 'sha256': hashlib.sha256(prereg_frozen).hexdigest()}
# Refuse a second invocation here: the original collector's first receipt is authoritative.
if (HERE / 'attempts').exists() or (HERE / 'manifests').exists():
    raise SystemExit('R143 attempt already exists; do not recapture')
with (HERE / 'lineage.json').open('x') as f:
    json.dump({'capture_commit': FROZEN, 'checks': checks}, f, indent=2, sort_keys=True)
    f.write('\n')
source = (ORIG / 'capture.py').read_text()
# Only output paths and cross-directory first-manifest check change; selection stays byte-for-byte.
replacements = [
    ("H=Path(__file__).resolve().parent\nROOT=H.parents[2]", "H=Path(__file__).resolve().parent\nOUT=Path(os.environ['R143_OUT'])\nROOT=H.parents[2]"),
    ("(H/'attempts').mkdir(exist_ok=True);(H/'manifests').mkdir(exist_ok=True)", "(OUT/'attempts').mkdir(exist_ok=True);(OUT/'manifests').mkdir(exist_ok=True)"),
    ("path=H/'manifests'/f'{block}-{gid}.json';matches=", "path=OUT/'manifests'/f'{block}-{gid}.json'; original_path=H/'manifests'/f'{block}-{gid}.json';matches="),
    ("if path.exists():reason='previously_enrolled'", "if path.exists() or original_path.exists() or path.name in PRIOR_NAMES:reason='previously_enrolled'"),
    ("receipt=H/'attempts'/f'{run}.json.gz'", "receipt=OUT/'attempts'/f'{run}.json.gz'"),
    ("receipt.relative_to(H)", "receipt.relative_to(OUT)"),
    ("put(H/'attempts'/f'{run}.summary.json',summary)", "put(OUT/'attempts'/f'{run}.summary.json',summary)"),
]
for old, new in replacements:
    if source.count(old) < 1 or (old != 'receipt.relative_to(H)' and source.count(old) != 1):
        raise SystemExit('Unexpected frozen source structure; no capture')
    source = source.replace(old, new)
os.environ['R143_OUT'] = str(HERE)
sys.argv = [str(ORIG / 'capture.py'), 'discovery']
exec(compile(source, str(ORIG / 'capture.py'), 'exec'), {'__name__': '__main__', '__file__': str(ORIG / 'capture.py'), 'PRIOR_NAMES': {p.name for p in found}})
