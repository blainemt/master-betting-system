#!/usr/bin/env python3
"""Independently verify selection membership and recorded loss summaries."""
import csv
import gzip
import json
import math
from collections import defaultdict
from pathlib import Path

root = Path('research/model_continuous')
def read(name):
    with gzip.open(root/name, 'rt', newline='') as f:
        return list(csv.DictReader(f))
def key(r): return (r['gid'], r['pid'], r['market'])
transition = read('round_157/structured_rows.csv.gz')
restored = {key(x) for x in transition if x['before_excluded']=='1' and x['after_excluded']=='0'}
old = {key(x) for x in transition if x['before_excluded']=='0' and x['after_excluded']=='0'}
excluded = {key(x) for x in transition if x['after_excluded']=='1'}
assert len(restored)==289 and len(old)==3854 and len(excluded)==34
assert not (restored & old or restored & excluded or old & excluded)
rows = read('round_158/corrected_rows.csv.gz')
original = read('round_158/original_rows.csv.gz')
original_by_key = {(key(r),r['bucket']):r for r in original}
assert len(original_by_key)==len(original)
cells = defaultdict(list)
for r in rows:
    k=key(r); group='restored' if k in restored else 'previously_included'
    assert k in restored or k in old
    if group=='previously_included':
        old_row=original_by_key[(k,r['bucket'])]
        assert all(r[x]==old_row[x] for x in ('p_clock','p_ignore','y','current'))
    p=float(r['p_clock']); q=float(r['p_ignore']); y=int(r['y'])
    clip=lambda a: max(.001,min(.999,a))
    lp=-(y*math.log(clip(p))+(1-y)*math.log1p(-clip(p)))
    lq=-(y*math.log(clip(q))+(1-y)*math.log1p(-clip(q)))
    values=((p-y)**2-(q-y)**2,lp-lq,k,r['gid'])
    cells[(group,r['market'])].append(values)
    cells[(group,'all')].append(values)
    cells[('all','all')].append(values)
expected=json.loads((root/'round_160/selection_results.json').read_text())
def verify(values, s):
    n=len(values)
    assert n==s['snapshots']
    assert len({x[2] for x in values})==s['records']
    assert len({x[3] for x in values})==s['games']
    if n:
        assert abs(math.fsum(x[0] for x in values)/n-s['clock_minus_ignore_brier'])<1e-12
        assert abs(math.fsum(x[1] for x in values)/n-s['clock_minus_ignore_log_loss'])<1e-12
for group in ('previously_included','restored'):
    verify(cells[(group,'all')], expected['groups'][group])
    for market,s in expected['markets'].items(): verify(cells[(group,market)],s[group])
verify(cells[('all','all')],expected['all'])
for metric in ('clock_minus_ignore_brier','clock_minus_ignore_log_loss'):
    assert abs(expected['all'][metric]-expected['groups']['previously_included'][metric]-expected['aggregate_change'][metric])<1e-12
result={'transition_records':len(transition),'previously_included_records':len(old),'restored_records':len(restored),
        'remaining_excluded_records':len(excluded),'corrected_snapshots':len(rows),'original_snapshots':len(original),
        'restored_games':len({x[3] for x in cells[('restored','all')]}),
        'checks':'Membership sets, original paired rows, all group and market counts and losses, and aggregate changes independently verified.'}
(root/'round_160/selection_verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
