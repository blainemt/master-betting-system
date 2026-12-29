#!/usr/bin/env python3
"""Independent reconciliation from stored margins, not recalculated asks."""
import json, statistics
from collections import defaultdict
from pathlib import Path
root=Path(__file__).resolve().parent
screen=json.loads((root.parent/'round_137'/'2026-12-01.screen.json').read_text())
out=json.loads((root/'hurdle_results.json').read_text())
groups=defaultdict(list)
for row in screen['pairs']:
    groups[row['family']].append(row)
report={}
for family, rows in sorted(groups.items()):
    ref=out['family'][family]
    b=[-r['margin'] for r in rows]; s=[-r['stress_margin'] for r in rows]
    for k, value in [('base_hurdle_min', min(b)), ('base_hurdle_median', statistics.median(b)), ('base_hurdle_mean', statistics.mean(b)), ('base_hurdle_max', max(b)), ('stress_hurdle_min', min(s)), ('stress_hurdle_median', statistics.median(s)), ('stress_hurdle_mean', statistics.mean(s)), ('stress_hurdle_max', max(s))]:
        assert abs(ref[k]-value)<1e-12, (family,k)
    report[family]={'checked':len(rows),'stressed_legs_capped_at_99c':sum((r['ask_yes']+.01>.99)+(r['ask_no']+.01>.99) for r in rows)}
(root/'verification.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print(json.dumps(report,indent=2,sort_keys=True))
