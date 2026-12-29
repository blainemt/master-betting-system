#!/usr/bin/env python3
"""Outcome-blind, read-only P1 readiness snapshot; never issues a certificate."""
import ast
from datetime import datetime, timezone, date
import hashlib
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from research.calibration_registry import registry


def literal(path, name):
    tree = ast.parse(path.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(f'{name} not found in {path}')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


now = datetime.now(timezone.utc)
release = registry.current()  # verifies the pointer and all bundled file hashes
activation = json.loads((ROOT/'research/calibration_registry/activation.json').read_text())
dates_path = ROOT/'research/overnight_nov3/queue/cert_path_focus_20261105_1609/prospective_dates.json'
dates = json.loads(dates_path.read_text())['dates']
windows = {}
for name in ('validation', 'test'):
    days = sorted(date.fromisoformat(x['pacific_date']) for x in dates if x['window'] == name)
    windows[name] = dict(first=days[0].isoformat(), last=days[-1].isoformat(),
                         scheduled_dates=len(days),
                         window_ended=now.astimezone(ZoneInfo('America/Los_Angeles')).date() > days[-1])
forward = ROOT/'research/megaparlay/forward.py'
builder = ROOT/'research/megaparlay/build.py'
publisher = ROOT/'research/overnight_nov3/queue/honest_finish_20261105_1115/recovery/publish.py'
protocol = ROOT/'research/overnight_nov3/queue/cert_path_focus_20261105_1609/PROTOCOL.md'
paths = [forward, builder, publisher, protocol, dates_path, ROOT/'research/calibration_registry/registry.py']
result = dict(observed_at_utc=now.isoformat(), observed_at_pacific=now.astimezone(ZoneInfo('America/Los_Angeles')).isoformat(),
              snapshot=dict(version=release['version'], enabled=activation.get('enabled'),
                            activation_version=activation.get('version'),
                            valid_until=release['valid_until'],
                            expired=now >= registry.instant(release['valid_until']),
                            operational_certificates=len(release['operational_certificates']),
                            pointer_and_bundled_hashes_valid=True),
              registered_windows=windows,
              forward_policies=literal(forward,'POLICIES'),
              builder_selection_policy=literal(builder,'SELECTION_POLICY'),
              builder_eligibility_policy=literal(builder,'ELIGIBILITY_POLICY'),
              source_sha256={str(p.relative_to(ROOT)): sha(p) for p in paths},
              interpretation='No outcome or quote was read; this is not an OOS test or a search of all potential cohorts.')
print(json.dumps(result, indent=2, sort_keys=True))
