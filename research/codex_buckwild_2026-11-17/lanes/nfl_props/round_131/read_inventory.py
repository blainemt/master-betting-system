#!/usr/bin/env python3
"""Read requested unsealed top-level reports and record an integrity manifest."""
from pathlib import Path
import hashlib,json,re
D=Path(__file__).resolve().parent
root=D.parents[2]
files=sorted(root.glob('round_*/REPORT.md'),key=lambda p:int(re.search(r'round_(\d+)',str(p)).group(1)))
entries=[]
for p in files:
    data=p.read_bytes()
    entries.append({'path':str(p.relative_to(root)),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)})
(D/'prior_reports_manifest.json').write_text(json.dumps({'n_reports':len(entries),'files':entries},indent=2)+'\n')
print('Read',len(entries),'unsealed top-level reports; bytes',sum(e['bytes'] for e in entries))
