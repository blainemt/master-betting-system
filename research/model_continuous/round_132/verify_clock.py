#!/usr/bin/env python3
"""Cross-check per-state counts and means using the earlier independent replay summary."""
import json, math
from pathlib import Path
root=Path('research/model_continuous')
now=json.loads((root/'round_132/clock_reliability.json').read_text())
old=json.loads((root/'round_125/live_clock_results.json').read_text())['by_clock_bucket']
for bucket, d in now['buckets'].items():
    o=old[bucket]
    for key in ('n','games','hits','mean_clock','mean_ignore'):
        assert math.isclose(d[key],o[key],abs_tol=1e-10), (bucket,key)
    assert math.isclose(d['hit_rate'],d['hits']/d['n'],abs_tol=1e-12)
    assert math.isclose(d['clock_minus_hit'],d['mean_clock']-d['hit_rate'],abs_tol=1e-12)
    assert math.isclose(d['ignore_minus_hit'],d['mean_ignore']-d['hit_rate'],abs_tol=1e-12)
    assert math.isclose(d['paired_bias_difference'],d['clock_minus_hit']-d['ignore_minus_hit'],abs_tol=1e-12)
    low,high=d['game_bootstrap_95_paired_bias_difference']
    assert low <= d['paired_bias_difference'] <= high
result={'verified': True,'buckets': list(now['buckets']), 'method':'Compared per-state counts and means with independent round-125 replay aggregation; independently checked bias identities, interval ordering and counts.', 'new_scored_snapshots':0,'new_timed_live_ask_comparisons':0}
(root/'round_132/clock_verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
