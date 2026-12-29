#!/usr/bin/env python3
"""Verify saved R3 aggregate table and ledger only; no row-level outcomes."""
import csv, hashlib, json
from collections import Counter
from pathlib import Path

root = Path('research/model_continuous')
r3 = root / 'overnight_2026-12-02/r3_factors_mainlines_2526'
paths = [r3/'PREREG.md', r3/'README.md', r3/'score.py', r3/'out/results.csv', root/'LOOK_LEDGER.jsonl']
hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
with (r3/'out/results.csv').open(newline='') as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 68
assert len({r['cell'] for r in rows}) == 17
assert Counter(r['stat'] for r in rows) == {k:17 for k in ('coef_g','dBrier','dLogloss','edge_r_cents')}
coef=[r for r in rows if r['stat']=='coef_g']
available=[r for r in coef if r['lo'] and r['hi']]
excludes=[r['cell'] for r in available if float(r['lo'])>0 or float(r['hi'])<0]
selected={}
for cell in ('nba|ML|YES|rest_diff', 'nba|TOTAL|YES|b2b_count'):
    selected[cell]={r['stat']:{k:r[k] for k in ('est','lo','hi','n','n_games','holm_p')} for r in rows if r['cell']==cell}
assert all(len(v)==4 for v in selected.values())
ledger=[json.loads(line) for line in (root/'LOOK_LEDGER.jsonl').read_text().splitlines() if line.strip()]
ids=('r1_kx_mainlines_2526_nba','r1_kx_mainlines_2526_nhl')
counts={s: dict(Counter(r['round'] for r in ledger if r['sample_id']==s)) for s in ids}
registered={r['variant']:r for r in ledger if r['round']=='overnight_r3_20261202' and r['sample_id'] in ids}
assert len(registered)==68
for r in rows:
    k=r['cell']+'|'+r['stat']
    assert k in registered, k
    q=registered[k]
    assert q['sample_id'] == 'r1_kx_mainlines_2526_'+r['cell'].split('|')[0]
    assert q['n']==int(r['n'])
    if q['effect'] is not None:
        assert abs(q['effect']-float(r['est']))<1e-12
        assert all(abs(x-float(y))<1e-12 for x,y in zip(q['ci'],(r['lo'],r['hi'])))
result={'input_sha256':hashes,'saved_rows':len(rows),'cells':17,'coefficient_intervals_available':len(available),'coefficient_intervals_excluding_zero':excludes,'sample_ledger_counts_by_round':counts,'r3_rows_registered':len(registered),'selected_published_statistics':selected,'new_scores':0}
(root/'round_449'/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
