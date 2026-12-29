#!/usr/bin/env python3
"""Audit only R789's published empty summary metadata and compressed receipt bytes."""
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'codex_buckwild_2026-11-17' / 'round_789'
REV = '91a9d49bb'

def git_bytes(name):
    rel = 'research/codex_buckwild_2026-11-17/round_789/' + name
    return subprocess.check_output(['git', 'show', REV + ':' + rel], cwd=ROOT.parent)

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def check(prefix, target):
    name = prefix + 'cohort.json'
    receipt = prefix + 'receipt.json.gz'
    summary_bytes = (SOURCE / name).read_bytes()
    receipt_bytes = (SOURCE / receipt).read_bytes()
    original_summary = git_bytes(name)
    original_receipt = git_bytes(receipt)
    summary = json.loads(summary_bytes)
    selected = summary.get('selected')
    counts = summary.get('counts', {})
    checks = {
        'summary_identical_to_report_commit': summary_bytes == original_summary,
        'receipt_identical_to_report_commit': receipt_bytes == original_receipt,
        'receipt_matches_summary_hash': sha(receipt_bytes) == summary.get('receipt_sha256'),
        'target_matches': summary.get('target') == target,
        'coverage_failure': summary.get('status') == 'COVERAGE_FAILURE',
        'selected_is_empty_list': isinstance(selected, list) and len(selected) == 0,
        'selected_count_zero': counts.get('selected_games') == 0,
        'error_list_empty': summary.get('errors') == [],
    }
    return {'cohort': prefix or 'original', 'checks': checks,
            'passed': all(checks.values()),
            'summary_sha256': sha(summary_bytes), 'receipt_sha256': sha(receipt_bytes)}

if __name__ == '__main__':
    reports = [check('', '2026-12-01'), check('b_', '2026-12-02')]
    print(json.dumps({'source_revision': REV, 'cohorts': reports}, indent=2))
    if not all(r['passed'] for r in reports):
        raise SystemExit(1)
