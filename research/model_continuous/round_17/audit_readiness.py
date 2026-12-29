#!/usr/bin/env python3
"""Outcome-blind audit of named registry pointers, protocol dates and source hashes."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PROTOCOL = ROOT / 'research/overnight_nov3/queue/cert_path_focus_20261105_1609'
REGISTRY = ROOT / 'research/calibration_registry'
paths = [
    'research/overnight_nov3/queue/cert_path_focus_20261105_1609/PROTOCOL.md',
    'research/overnight_nov3/queue/cert_path_focus_20261105_1609/prospective_dates.json',
    'research/overnight_nov3/queue/honest_finish_20261105_1115/recovery/publish.py',
    'research/calibration_registry/registry.py',
    'research/megaparlay/build.py',
    'research/megaparlay/forward.py',
    'research/megaparlay/paper_scope.py',
    'research/megaparlay/grade_forward.py',
]


def load(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def at(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def main():
    checked = datetime.now(timezone.utc)
    pointer = load(REGISTRY / 'current.json')
    activation = load(REGISTRY / 'activation.json')
    snapshot_path = REGISTRY / pointer['path']
    snapshot = load(snapshot_path)
    dates = load(PROTOCOL / 'prospective_dates.json')['dates']
    windows = {}
    for name in ('validation', 'test'):
        entries = [d for d in dates if d['window'] == name]
        local_dates = [d['pacific_date'] for d in entries]
        assert len(local_dates) == len(set(local_dates))
        windows[name] = {
            'scheduled_dates': len(entries), 'first': min(local_dates),
            'last': max(local_dates),
            'deadlines_elapsed': sum(at(d['seal_deadline_utc']) <= checked for d in entries),
            'deadlines_remaining': sum(at(d['seal_deadline_utc']) > checked for d in entries),
        }
    result = {
        'checked_utc': checked.isoformat(),
        'windows': windows,
        'snapshot': {
            'version': snapshot['version'], 'activation_version': activation['version'],
            'enabled': activation['enabled'], 'valid_until': snapshot['valid_until'],
            'expired': checked >= at(snapshot['valid_until']),
            'pointer_hash_matches': digest(snapshot_path) == pointer['sha256'],
            'operational_certificates': len(snapshot['operational_certificates']),
        },
        'source_sha256': {p: digest(ROOT / p) for p in paths},
        'scope': 'Named metadata and source hashes only; no seals, quotes, grades, outcomes or databases examined.',
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
