#!/usr/bin/env python3
"""Exploratory, outcome-blind arithmetic on R790's immutable pregame freeze."""
import hashlib, json, math, statistics, subprocess

PATH = 'research/codex_buckwild_2026-11-17/round_790/cohort.json'
EXPECTED = 'ff6558cdc25531bef94173d4c6c20a5dc3c0b7c8fff896d1e8e1678896f51972'
raw = subprocess.check_output(['git', 'show', 'b217118360a18a0486126cf391c8cd0ca927cc4e:' + PATH])
assert hashlib.sha256(raw).hexdigest() == EXPECTED
cohort = json.loads(raw)
assert cohort['status'] == 'WAITING', cohort['status']
rows = cohort['selected']
assert len(rows) == 43
screened = [r for r in rows if r['candidate']]
assert len(screened) == 12
records = []
for r in screened:
    p, q = float(r['forecast']), float(r['ask'])
    assert .01 < p < .99 and abs(r['gap'] - (p-q)) < 1e-8 and p-q >= .05-1e-9
    m = p / .8
    assert 0 < m <= 1
    # Fixed 1-contract illustrative rounded-up fee, not an authenticated fill.
    fee = math.ceil((.07 * q * (1-q) - 1e-12) * 100) / 100
    records.append((m, q, fee, (q+fee)/m, p-q-fee))
def stat(vals):
    return {'min': min(vals), 'median': statistics.median(vals), 'max': max(vals), 'mean': statistics.mean(vals)}
out = {'scope':'R790 43 frozen pregame rows, 12 published screened rows; no settlement or outcome fields',
       'source_sha256':EXPECTED, 'cohort_n':len(rows), 'screen_n':len(screened),
       'm_moneyline_midpoint':stat([x[0] for x in records]),
       'screen_ask':stat([x[1] for x in records]),
       'illustrative_conditional_breakeven':stat([x[3] for x in records]),
       'screen_count_breakeven_above_assumed_080':sum(x[3] > .8 for x in records),
       'screen_count_nonpositive_assumed_net_margin':sum(x[4] <= 0 for x in records),
       'assumptions':'m must equal true win probability; rounded-up hypothetical one-contract 7% fee proxy; no authenticated execution; no inference of conditional cover or edge'}
print(json.dumps(out, indent=2, sort_keys=True))
