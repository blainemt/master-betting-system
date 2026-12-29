#!/usr/bin/env python3
"""Reproduce the published reliability table; never read the outcome rows."""
import hashlib
import json
from pathlib import Path

base = Path('research/model_continuous/reliability_2026-11-29')
round_dir = Path('research/model_continuous/round_490')
source = base / '2026-12-08_REFRESH.md'
verification_path = Path('research/model_continuous/round_472/reliability_verification.json')
output = base / '2026-12-09_REFRESH.md'
verification = json.loads(verification_path.read_text())

def table(text):
    rows = [line for line in text.splitlines() if line.startswith('|')]
    assert len(rows) == 8
    return rows

rows = table(source.read_text())
names = ['<50', '50-60', '60-70', '70-80', '80-90', '90-95']
for row, name in zip(rows[2:], names, strict=True):
    cells = [v.strip() for v in row.strip('|').split('|')]
    v = verification['buckets'][name]
    assert [int(cells[i].replace(',', '')) for i in (1, 2, 3)] == [v['n'], v['games'], v['hits']]
    assert cells[4] == f"{100 * v['hits'] / v['n']:.2f}%"
    assert cells[5] == f"{100 * v['mean_p']:.2f}%"
    assert cells[6] == f"{100 * v['mean_ask']:.2f}%"
assert sum(verification['buckets'][name]['n'] for name in names) == verification['all']['n'] == 5020
assert sum(verification['buckets'][name]['hits'] for name in names) == verification['all']['hits'] == 2304
assert verification['source_rows'] == 5262 and verification['excluded'] == 242
assert verification['source_rows'] - verification['excluded'] == verification['all']['n']
assert verification['all']['games'] == 16
refresh = '''# Printed Model % reliability — December 9, 2026

The strongest counterargument is that these are the same selected, correlated November 29 paper sides already studied; this repeat provides no new evidence that the model beats Kalshi. Confidence is high in the checked published arithmetic and low in generalization.

This refresh reproduces the December 8 published table without reopening outcomes or adding a sensitivity. Of 5,262 source ticker-sides, 242 were conservatively excluded, leaving 5,020 sides in 16 games with 2,304 hits. Related rungs and opposite sides are dependent; recorded asks are quotes, not verified fills. This repeat adds 0 newly scored sides and 0 new held-out comparisons.

''' + '\n'.join(rows) + '''

Source: [December 8 refresh](2026-12-08_REFRESH.md), checked against [round 472's previously verified aggregates](../round_472/reliability_verification.json). The [round 490 check](../round_490/verify_refresh.py) verifies the published arithmetic, not original source provenance. No coefficient was fitted and nothing was promoted.
'''
if output.exists():
    assert output.read_text() == refresh, 'Another refresh exists; do not overwrite it.'
else:
    with output.open('x') as f:
        f.write(refresh)
assert table(output.read_text()) == rows
files = [source, verification_path, output]
result = {'verification':'passed', 'source_sides':verification['source_rows'], 'excluded':verification['excluded'], 'retained':verification['all']['n'], 'games':verification['all']['games'], 'hits':verification['all']['hits'], 'newly_scored':0, 'sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
(round_dir / 'reliability_verification.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
