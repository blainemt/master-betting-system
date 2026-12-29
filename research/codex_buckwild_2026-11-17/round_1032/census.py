#!/usr/bin/env python3
"""Pre-outcome index of direct-round college preregistration metadata only."""
import io, json, re, subprocess
from pathlib import Path
root=Path('research/codex_buckwild_2026-11-17')
REV='abf1b53e3'  # immutable tree recorded at this assessment
paths=subprocess.check_output(['git','ls-tree','-r','--name-only',REV,'--',str(root)],text=True).splitlines()
paths=[p for p in paths if re.fullmatch(re.escape(str(root))+r'/round_\d+/PREREG\.md',p) and int(re.search(r'round_(\d+)',p).group(1))<1032]
# Batch reads immutable committed protocols only, never reports, cohorts, prices or outcomes.
proc=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
raw,_=proc.communicate(''.join(REV+':'+p+'\n' for p in paths).encode())
stream=io.BytesIO(raw)
rows=[]
for p in paths:
    header=stream.readline().decode().strip().split()
    if len(header)!=3 or header[1]!='blob': raise RuntimeError((p,header))
    data=stream.read(int(header[2])); stream.read(1)
    s=data.decode('utf-8','replace')
    if not re.search(r'(?i)\b(?:NCAAB|NCAAMB|CBB|college basketball|college hoops)\b',s): continue
    lines=s.splitlines()
    # Show prospective-window hints only; this is not a gate determination.
    matches=[(i+1,l.strip()) for i,l in enumerate(lines) if re.search(r'(?i)\b(?:embargo|sealed|seal|not before|no earlier|after .*sett|score only|grade only|window|cohort|nov(?:ember)?\s+2[0-9]|dec(?:ember)?\s+[1-9])\b',l)]
    rows.append({'round':int(re.search(r'round_(\d+)',p).group(1)), 'path':p,'hints':[{'line':i,'text':l[:340]} for i,l in matches[:5]]})
if proc.wait()!=0: raise RuntimeError('git cat-file failure')
out={'source':REV+' committed direct-round PREREG.md only; no outcome or member reads', 'direct_preregs_indexed':len(paths),'college_keyword_preregs':len(rows),'rows':rows}
Path('research/codex_buckwild_2026-11-17/round_1032/census.json').write_text(json.dumps(out,indent=2)+'\n')
print('indexed',len(paths),'college_keyword',len(rows))
for r in rows:
    print(r['round'], ' | '.join(x['text'][:130] for x in r['hints'][:2]))
