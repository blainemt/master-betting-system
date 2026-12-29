#!/usr/bin/env python3
"""List timing-related key paths/types only, without printing scalar values."""
from collections import defaultdict
from pathlib import Path
import json, re, hashlib
base=Path(__file__).resolve().parent.parent/'round_136'
files=sorted(base.glob('nhl_*_boxscore.json'))+sorted(base.glob('nhl_*_play-by-play.json'))
assert len(files)==18
paths=defaultdict(set)

def walk(x,path,source):
    if isinstance(x,dict):
        for k,v in x.items():
            p=f'{path}.{k}' if path else k
            if re.search(r'time|date|clock|start',k,re.I):
                paths[(p,type(v).__name__)].add(source)
            walk(v,p,source)
    elif isinstance(x,list):
        for v in x: walk(v,path+'[]',source)
for f in files:
    walk(json.loads(f.read_bytes()),'',f.name)
result={'source_count':len(files),'paths':[{'path':p,'type':t,'files':len(src)} for (p,t),src in sorted(paths.items())], 'source_sha256':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in files}, 'interpretation':'Names and types do not establish timestamp semantics; no scalar values or outcomes were extracted.'}
out=Path(__file__).with_name('timing_inventory.json')
out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({'source_count':len(files),'paths':result['paths']},indent=2))
