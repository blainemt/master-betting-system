#!/usr/bin/env python3
"""Adaptive precommitted field-key audit of unique split-docs, no values."""
import json,sqlite3
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import quote
P=Path(__file__).resolve().parent
c=sqlite3.connect('file:'+quote(str(P.parents[3]/'firecrawl_sources'/'fc_signals.db'))+'?mode=ro',uri=True,timeout=30)
c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
query="""SELECT DISTINCT CASE WHEN s.game_date_pt <= '2026-11-15' THEN 'discovery' ELSE 'validation' END,p.doc_id,d.meta_json FROM schedule s JOIN picks p ON p.game_key=s.game_key AND p.sport=s.sport JOIN docs d ON d.doc_id=p.doc_id WHERE s.sport='nba' AND ((s.game_date_pt BETWEEN '2026-10-21' AND '2026-11-15') OR (s.game_date_pt BETWEEN '2026-11-16' AND '2026-11-23'))"""
results={s:{'documents':0,'objects':0,'key_entries':Counter(),'key_nonempty_entries':Counter(),'key_documents':defaultdict(set)} for s in ('discovery','validation')}
for split,doc,raw in c.execute(query):
    r=results[split];r['documents']+=1
    try:v=json.loads(raw)['json']['injury_or_rotation_notes']
    except (ValueError,TypeError,KeyError):continue
    if not isinstance(v,list):continue
    for x in v:
        if not isinstance(x,dict):continue
        r['objects']+=1
        for k,val in x.items():
            if not isinstance(k,str) or len(k)>64:raise ValueError('unexpected key')
            r['key_entries'][k]+=1;r['key_documents'][k].add(doc)
            if val is not None and val != '' and val != [] and val != {}:r['key_nonempty_entries'][k]+=1
c.close()
out={}
for s,r in results.items():
    out[s]={'documents':r['documents'],'objects':r['objects'],'keys':{k:{'entries':r['key_entries'][k],'nonempty_entries':r['key_nonempty_entries'][k],'documents':len(r['key_documents'][k])} for k in sorted(r['key_entries'])}}
(P/'key_summary.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2,sort_keys=True))
