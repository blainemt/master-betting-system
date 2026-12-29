#!/usr/bin/env python3
"""Verify saved, unpriced replay; no live databases or ticket receipts."""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
rows = ROOT / 'research/model_continuous/round_158/corrected_rows.csv.gz'
prior = ROOT / 'research/model_continuous/round_158/corrected_results.json'
audit = ROOT / 'research/model_continuous/live_clock_2026-11-29/output.json'
grade = ROOT / 'research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6/grades.jsonl'
refresh = ROOT / 'research/model_continuous/reliability_2026-11-29/2026-12-01_REFRESH.md'
def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()
prior_data = json.loads(prior.read_text())
audit_data = json.loads(audit.read_text())
brier = []
ll = []
games = set()
with gzip.open(rows, 'rt', newline='') as f:
    for row in csv.DictReader(f):
        y = int(row['y'])
        old, new = float(row['p_ignore']), float(row['p_clock'])
        assert y in (0, 1) and 0 <= old <= 1 and 0 <= new <= 1
        brier.append((new-y)**2 - (old-y)**2)
        old, new = min(.999,max(.001,old)), min(.999,max(.001,new))
        loss = lambda p: -y*math.log(p)-(1-y)*math.log1p(-p)
        ll.append(loss(new) - loss(old))
        games.add(row['gid'])
n = len(brier)
b = math.fsum(brier)/n
l = math.fsum(ll)/n
assert n == prior_data['overall']['n'] and len(games) == prior_data['overall']['games']
assert abs(b-prior_data['overall']['brier_clock_minus_ignore']) < 1e-12
assert abs(l-prior_data['overall']['ll_clock_minus_ignore']) < 1e-12
assert prior_data['n_ask'] == 0
assert (audit_data['n'], audit_data['n_games'], audit_data['n_ask']) == (0,0,0)
assert audit_data['brier_clock_minus_ignore'] is None and audit_data['log_loss_clock_minus_ignore'] is None
assert refresh.is_file()
result = {'source_sha256': {str(p.relative_to(ROOT)): digest(p) for p in (rows,prior,audit,grade,refresh)}, 'reused_historical_unpriced_snapshots':n, 'historical_games':len(games), 'clock_minus_ignore_brier':b, 'clock_minus_ignore_log_loss':l, 'eligible_live_snapshots_in_saved_audit':audit_data['n'], 'timed_live_asks_in_saved_audit':audit_data['n_ask'], 'new_exposed_comparisons':0, 'new_heldout_oos_comparisons':0, 'promotions':0}
assert result['source_sha256'][str(grade.relative_to(ROOT))] == '5c9318ba835c830c894798a75aa2a7e9d1d66c23bfd9964041904247800f15f1'
(HERE/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2,sort_keys=True))
