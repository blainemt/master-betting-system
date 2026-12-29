#!/usr/bin/env python3
"""Check the published fixed reliability summary against retained rows."""
import hashlib
import json
from collections import defaultdict
from pathlib import Path

root = Path('research/model_continuous')
rows_path = root / 'round_440/reliability_rows.jsonl'
summary_path = root / 'round_440/reliability_results.json'
rows = [json.loads(line) for line in rows_path.read_text().splitlines() if line]
published = json.loads(summary_path.read_text())
assert len({(r['ticker'], r['side']) for r in rows}) == len(rows)
groups = defaultdict(list)
for row in rows:
    p, a, y = row['p'], row['ask'], row['y']
    assert .05 < p < .95 and 0 <= a <= 1 and y in (0, 1)
    bucket = next(label for upper, label in ((.5, '<50'), (.6, '50-60'), (.7, '60-70'), (.8, '70-80'), (.9, '80-90'), (.95, '90-95')) if p < upper)
    assert bucket == row['bucket']
    groups[bucket].append(row)

def stats(group):
    return {'n': len(group), 'games': len({r['game'] for r in group}),
            'hits': sum(r['y'] for r in group),
            'mean_p': sum(r['p'] for r in group)/len(group),
            'mean_ask': sum(r['ask'] for r in group)/len(group)}

all_stats = stats(rows)
assert all_stats == published['all']
assert {k: stats(groups[k]) for k in published['buckets']} == published['buckets']
assert published['source_rows'] == len(rows) + published['excluded_saturated_or_flagged']
result = {'verification': 'passed', 'rows_sha256': hashlib.sha256(rows_path.read_bytes()).hexdigest(),
          'summary_sha256': hashlib.sha256(summary_path.read_bytes()).hexdigest(),
          'source_rows': published['source_rows'], 'excluded': published['excluded_saturated_or_flagged'],
          'all': all_stats, 'buckets': {k: stats(groups[k]) for k in published['buckets']}}
Path('research/model_continuous/round_472/reliability_verification.json').write_text(json.dumps(result, indent=2)+'\n')
print(json.dumps(result, indent=2))
