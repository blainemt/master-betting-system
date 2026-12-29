"""Independently verify saved synthetic counts and source fingerprints."""
import hashlib
import json
from pathlib import Path
p = Path(__file__).resolve().parent
result = json.loads((p/'synthetic_results.json').read_text())
rows = result['cases']
assert len({r['case'] for r in rows}) == len(rows)
checks = {
    'count':len(rows),
    'expected_positive':sum(r['expected_accept'] is True for r in rows),
    'expected_negative':sum(r['expected_accept'] is False for r in rows),
    'original_negative_accepts':sum(r['expected_accept'] is False and r['original'] is None for r in rows),
    'round347_negative_accepts':sum(r['expected_accept'] is False and r['round347'] is None for r in rows),
    'candidate_negative_accepts':sum(r['expected_accept'] is False and r['candidate'] is None for r in rows),
    'candidate_positive_rejects':sum(r['expected_accept'] is True and r['candidate'] is not None for r in rows),
}
for k,v in checks.items():
    assert result[k] == v, (k,result[k],v)
for name, digest in result['sha256'].items():
    assert hashlib.sha256((p/name).read_bytes()).hexdigest() == digest
print(json.dumps(checks, sort_keys=True))
