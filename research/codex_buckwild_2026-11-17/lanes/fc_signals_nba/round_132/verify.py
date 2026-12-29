#!/usr/bin/env python3
import json,re,sqlite3,unicodedata
from pathlib import Path
from urllib.parse import quote
P=Path(__file__).resolve().parent
c=sqlite3.connect('file:'+quote(str(P.parents[3]/'firecrawl_sources'/'fc_signals.db'))+'?mode=ro',uri=True,timeout=30)
c.execute('PRAGMA query_only=ON')
def rx(p,x): return int(isinstance(x,str) and re.search(p,x,re.I) is not None)
def norm(x): return ' '.join(unicodedata.normalize('NFKC',x).casefold().split()) if isinstance(x,str) else None
c.create_function('rx',2,rx);c.create_function('normalize_name',1,norm)
q='''WITH base AS (SELECT DISTINCT CASE WHEN s.game_date_pt <= '2026-11-15' THEN 'discovery' ELSE 'validation' END AS part,p.doc_id,d.meta_json FROM schedule s JOIN picks p ON s.game_key=p.game_key AND s.sport=p.sport JOIN docs d ON d.doc_id=p.doc_id WHERE s.sport='nba' AND ((s.game_date_pt BETWEEN '2026-10-21' AND '2026-11-15') OR (s.game_date_pt BETWEEN '2026-11-16' AND '2026-11-23'))), entries AS (SELECT part, doc_id,json_extract(j.value,'$.player') player,json_extract(j.value,'$.note') note FROM base,json_each(base.meta_json,'$.json.injury_or_rotation_notes') j WHERE j.type='object'), flags AS (SELECT *,rx('\\b(out|doubtful|inactive|sidelined|ruled out)\\b',note) a,rx('\\b(available|active|starting|cleared|probable)\\b',note) v,rx('\\b(if|unless|may|might|could|questionable)\\b',note) cond,rx('\\b(not|no|never|without)\\b',note) neg FROM entries WHERE typeof(note)='text' AND length(trim(note))>0) SELECT part,count(*),sum(a),sum(v),sum(cond),sum(neg),sum(a*v),sum(a*cond),sum(a*neg),count(DISTINCT doc_id || char(0) || normalize_name(player)) FROM flags GROUP BY part ORDER BY part'''
rows=c.execute(q).fetchall(); c.close()
summary=json.loads((P/'summary.json').read_text())
keys=['valid_note_entries','adverse','available','conditional','negation','adverse_available','adverse_conditional','adverse_negation','player_string_groups']
for row in rows:
    for key,n in zip(keys,row[1:]):
        assert summary[row[0]].get(key,0)==n,(row[0],key,n,summary[row[0]].get(key,0))
out={'matches':True,'columns':['split']+keys,'rows':rows,'scope':'Independent SQL JSON1 aggregation; does not validate meaning or source custody.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
