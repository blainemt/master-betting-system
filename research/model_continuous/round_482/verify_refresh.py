#!/usr/bin/env python3
"""Reproduce the already-published reliability table without reopening outcomes."""
import hashlib
import json
from pathlib import Path

base = Path('research/model_continuous/reliability_2026-11-29')
root = Path('research/model_continuous/round_482')
old = (base / '2026-12-04_REFRESH.md').read_text()
last = (base / '2026-12-05_REFRESH.md').read_text()
verification = json.loads(Path('research/model_continuous/round_472/reliability_verification.json').read_text())

def table(s):
    rows = [x for x in s.splitlines() if x.startswith('|')]
    assert len(rows) == 8
    return rows

assert table(old) == table(last)
names = ['<50', '50-60', '60-70', '70-80', '80-90', '90-95']
for line, name in zip(table(last)[2:], names, strict=True):
    cells = [x.strip() for x in line.strip('|').split('|')]
    v = verification['buckets'][name]
    assert [int(cells[i].replace(',', '')) for i in (1, 2, 3)] == [v['n'], v['games'], v['hits']]
    assert cells[4] == f"{100 * v['hits'] / v['n']:.2f}%"
    assert cells[5] == f"{100 * v['mean_p']:.2f}%"
    assert cells[6] == f"{100 * v['mean_ask']:.2f}%"
assert sum(verification['buckets'][x]['n'] for x in names) == verification['all']['n'] == 5020
assert sum(verification['buckets'][x]['hits'] for x in names) == verification['all']['hits'] == 2304
assert verification['source_rows'] - verification['excluded'] == verification['all']['n']
assert verification['all']['games'] == 16
refresh = '''# Printed Model % reliability — December 8, 2026

The strongest counterargument is that these are the same selected, correlated November 29 paper sides already studied; repeating them gives no new evidence of an edge. Confidence is high in the checked published arithmetic and low in generalization.

This refresh reproduces the published December 5 table without reopening outcomes or adding a sensitivity. The original 5,262 ticker-sides include 242 conservative exclusions, leaving 5,020 sides in 16 games and 2,304 hits. The sides include related rungs and opposite sides; asks are recorded quotes, not verified fills. This repeat contributes 0 newly scored sides and 0 new held-out comparisons.

'''+ '\n'.join(table(last)) + '''

Source: [December 5 refresh](2026-12-05_REFRESH.md); its values and table were checked against the [December 4 refresh](2026-12-04_REFRESH.md) and [round 472 independent verification](../round_472/reliability_verification.json). The [round 482 check](../round_482/verify_refresh.py) checks the published table and arithmetic, not the original source provenance. No coefficient was fitted and nothing was promoted.
'''
(base / '2026-12-08_REFRESH.md').write_text(refresh)
assert table(refresh) == table(last)
files = [base / '2026-12-04_REFRESH.md', base / '2026-12-05_REFRESH.md', Path('research/model_continuous/round_472/reliability_verification.json'), base / '2026-12-08_REFRESH.md']
result = {'verification': 'passed', 'source_sides': verification['source_rows'], 'excluded': verification['excluded'], 'retained': verification['all']['n'], 'games': verification['all']['games'], 'hits': verification['all']['hits'], 'newly_scored': 0, 'sha256': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
(root / 'reliability_verification.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
