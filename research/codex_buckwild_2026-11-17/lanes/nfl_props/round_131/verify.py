#!/usr/bin/env python3
"""Independent standard-library counts and period-specific physical-game coverage."""
import csv,json
from collections import Counter
from pathlib import Path
D=Path(__file__).resolve().parent
with (D.parent/'round_130/cohort.csv').open(newline='') as f: rows=list(csv.DictReader(f))
result={}
for label,years in [('2023',{2023}),('2024',{2024}),('2025',{2025}),('validation',{2024,2025})]:
    cur=[r for r in rows if int(r['season']) in years]; groups=[]
    for low in (True,False):
        g=[r for r in cur if (float(r['share'])<.5)==low]
        assert all((r['short']=='1')==low for r in g)
        counts=Counter(int(r['rn']) for r in g)
        groups.append({'n':len(g),'games':len({r['game'] for r in g}),'missing':sum(n for k,n in counts.items() if k!=1),'zero':counts[0],'multiple':sum(n for k,n in counts.items() if k>1)})
    result[label]={'low':groups[0],'high':groups[1]}
(D/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
