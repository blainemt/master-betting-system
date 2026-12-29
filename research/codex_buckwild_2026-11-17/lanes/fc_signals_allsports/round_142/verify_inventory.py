#!/usr/bin/env python3
import hashlib,json,re
from collections import Counter
from pathlib import Path
here=Path(__file__).resolve().parent
old=here.parent/'round_136'
inv=json.loads((here/'timing_inventory.json').read_text())
r=json.loads((old/'results.json').read_text())
files=sorted(old.glob('nhl_*_boxscore.json'))+sorted(old.glob('nhl_*_play-by-play.json'))
actual={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
nhl=[x for x in r['requests'] if 'api-web.nhle.com' in x['url']]
kalshi=[x for x in r['requests'] if 'kalshi' in x['url']]
assert len(files)==18 and actual==inv['source_sha256']
assert len(nhl)==18 and Counter(actual.values())==Counter(x['sha256'] for x in nhl)
assert len(kalshi)==9 and all(x['status']==403 for x in kalshi)
# Iterative traversal independently checks path/type coverage, suppressing values.
found={}
for f in files:
    stack=[('',json.loads(f.read_bytes()))]; seen=set()
    while stack:
        path,val=stack.pop()
        if isinstance(val,dict):
            for k,v in val.items():
                p=path+'.'+k if path else k
                if re.search('time|date|clock|start',k,re.I): seen.add((p,type(v).__name__))
                stack.append((p,v))
        elif isinstance(val,list): stack.extend((path+'[]',v) for v in val)
    for key in seen: found[key]=found.get(key,0)+1
expected={(r['path'],r['type']):r['files'] for r in inv['paths']}
assert found==expected
out={'verified_input_files':len(files),'hashes_match_round_136_request_metadata':True,'independent_path_type_counts_match':True,'prior_current_market_status_403':len(kalshi),'note':'Verification does not authenticate response origin, interpret timestamps, establish final settlement, or prove a fill.'}
(here/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
