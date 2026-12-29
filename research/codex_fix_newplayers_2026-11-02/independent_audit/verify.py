"""Verify saved paired receipts and record concurrent protected-file changes."""
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def read(name):
    return json.loads((OUT/name).read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


checks = {}
coverage = read('coverage.json')['counts']
with gzip.open(OUT/'graded_predictions.jsonl.gz', 'rt') as file:
    rows = [json.loads(line) for line in file]
checks['paired_count'] = len(rows) == coverage['paired_n']
checks['all_timestamps_proven_pregame'] = all(
    datetime.fromisoformat(r['shown_at'].replace('Z', '+00:00')) <
    datetime.fromisoformat(r['start_utc'].replace('Z', '+00:00')) for r in rows)
checks['no_incident_outcomes'] = all(r['date'] < '2026-11-02' for r in rows)
checks['all_binary_final_box_outcomes'] = all(
    r['actual'] != r['line'] and r['y'] == int(r['actual'] > r['line'] if r['side'] == 'over' else r['actual'] < r['line'])
    for r in rows)
for name in ['graded', 'historical']:
    metrics = read(name+'_metrics.json')
    for method in ['before', 'after']:
        checks[name+'_'+method+'_bucket_coverage'] = sum(
            r['n'] for r in metrics['calibration_buckets'] if r['method'] == method
        ) == metrics['overall']['all'][method]['n']
checks['candidate_not_promoted'] = not read('promotion_gate.json')['promote'] and read('candidate_model.json')['promotion_status'] == 'research_only'
checks['baseline_artifacts_unchanged'] = all(
    digest(ROOT/p) == expected for p, expected in read('baseline_artifact_hashes.json').items())
changes = []
before = read('protected_before.json')
for name, expected in before.items():
    path = ROOT/name
    actual = digest(path) if path.exists() else None
    if actual != expected:
        changes.append(dict(path=name, before=expected, after=actual,
                            mtime=path.stat().st_mtime if path.exists() else None))
real_changes = [r for r in changes if r['path'].startswith('data/real_bets/')]
checks['real_bet_files_unchanged'] = not real_changes
receipt = dict(existing_files_checked=len(before), changed=changes,
               changed_real_bet_files=len(real_changes),
               concurrent_list_output_changes=len(changes)-len(real_changes),
               note='This audit writes only its research subdirectory, its own model/tests, '
                    'the requested report and a parser source change. Concurrent list '
                    'output changes are recorded without reverting or overwriting them.')
(OUT/'protected_verification.json').write_text(json.dumps(receipt, indent=2)+'\n')
validation = dict(checks=checks, all_passed=all(checks.values()))
(OUT/'validation.json').write_text(json.dumps(validation, indent=2)+'\n')
print(json.dumps(validation, indent=2))
assert validation['all_passed']
