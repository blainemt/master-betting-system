#!/usr/bin/env python3
"""Check published reliability arithmetic without opening source outcomes."""
from pathlib import Path
import hashlib
import json

base = Path('research/model_continuous/reliability_2026-11-29')
files = [base / f'2026-12-{d}_REFRESH.md' for d in ('04', '05', '08')]
def rows(path):
    return [line for line in path.read_text().splitlines() if line.startswith('|')]
tables = [rows(p) for p in files]
assert all(table == tables[0] for table in tables)
assert len(tables[0]) == 8
sides = hits = 0
for row in tables[0][2:]:
    c = [v.strip() for v in row.strip('|').split('|')]
    n, h = int(c[1].replace(',', '')), int(c[3].replace(',', ''))
    assert c[4] == f'{100*h/n:.2f}%'
    sides += n
    hits += h
previous = json.loads(Path('research/model_continuous/round_472/reliability_verification.json').read_text())
assert (sides, hits) == (previous['all']['n'], previous['all']['hits'])
assert previous['source_rows'] - previous['excluded'] == sides
out = {'tables_equal': True, 'buckets': len(tables[0])-2, 'previously_scored_sides': sides, 'previously_scored_hits': hits, 'games_from_prior_verification': previous['all']['games'], 'source_sides_from_prior_verification': previous['source_rows'], 'excluded_from_prior_verification': previous['excluded'], 'new_scores': 0, 'sha256': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
Path('research/model_continuous/round_483/reliability_check.json').write_text(json.dumps(out, indent=2)+'\n')
print(json.dumps(out, indent=2))
