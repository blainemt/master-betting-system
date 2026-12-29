#!/usr/bin/env python3
"""Read and fingerprint available top-level historical reports without sealed data files."""
import hashlib,json,re
from collections import Counter
from pathlib import Path
P=Path(__file__).resolve().parent;root=P.parents[2]
files=sorted(root.glob('round_*/REPORT.md'),key=lambda p:int(p.parent.name.split('_')[-1]))
items=[];counts=Counter()
for p in files:
    raw=p.read_bytes();text=raw.decode('utf-8',errors='replace');lines=[x.strip() for x in text.splitlines() if x.strip()]
    n=int(p.parent.name.split('_')[-1]);title=lines[0][:180] if lines else '<empty>'
    counts['empty' if not lines else 'nonempty']+=1
    items.append({'round':n,'sha256':hashlib.sha256(raw).hexdigest(),'title':title})
output={'count':len(items),'empty':counts['empty'],'nonempty':counts['nonempty'],'reports':items,'note':'Headings and hashes are triage, not substantive independent review or evidence of replication.'}
(P/'prior_reports_manifest.json').write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps({'count':len(items),'empty':counts['empty'],'nonempty':counts['nonempty'],'latest':items[-1]['round'] if items else None}))
