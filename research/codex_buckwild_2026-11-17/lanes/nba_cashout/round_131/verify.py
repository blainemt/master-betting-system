#!/usr/bin/env python3
"""Independent reconciliation of stored synthetic output and prereg custody."""
import ast
import hashlib
import json
import subprocess
from decimal import Decimal
from pathlib import Path
p=Path(__file__).resolve().parent
out=json.loads((p/'results.json').read_text())
prereg=(p/'PREREG.md').read_bytes()
committed=subprocess.check_output(['git','show','bde399385:research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_131/PREREG.md'])
plan=out['plan_cases']; cases=out['evaluator_cases']
valid=next(x['result'] for x in cases if x['case']=='valid')
flags={
 'committed_prereg_matches':prereg==committed,
 'nine_plan_fixtures':len(plan)==9,
 'four_plan_mismatches':sum(x['actual_accept']!=x['expected_accept'] for x in plan)==4,
 'evaluator_all_match':all(x['expected_accept']==x['result']['eligible'] for x in cases),
 'evaluator_counts':len(cases)==24 and sum(x['result']['eligible'] for x in cases)==3,
 'valid_gross':Decimal(valid['gross'])==Decimal('1.10'),
 'valid_fee':Decimal(valid['fee'])==Decimal('0.0343'),
 'valid_net':Decimal(valid['net'])==Decimal('1.0657'),
 'stress_net':Decimal(valid['stress_net'])==Decimal('1.045574'),
 'arithmetic_all_pass':all(out['arithmetic_checks'].values()),
 'parse_audit':bool(ast.parse((p/'audit.py').read_text())),
}
(p/'verification.json').write_text(json.dumps({'checks':flags,'prereg_sha256':hashlib.sha256(prereg).hexdigest()},indent=2)+'\n')
print(json.dumps(flags,sort_keys=True))
if not all(flags.values()): raise SystemExit(1)
