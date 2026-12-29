#!/usr/bin/env python3
"""Independent SQL/JSON1 aggregate audit, limited to unsealed dates."""
import json,sqlite3
from pathlib import Path
from urllib.parse import quote
P=Path(__file__).resolve().parent
c=sqlite3.connect('file:'+quote(str(P.parents[3]/'firecrawl_sources/fc_signals.db'))+'?mode=ro',uri=True,timeout=30)
c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
q="""WITH d AS (
 SELECT DISTINCT CASE WHEN s.game_date_pt <= '2026-11-15' THEN 'discovery' ELSE 'validation' END AS split,p.doc_id,d.meta_json
 FROM schedule s JOIN picks p ON p.game_key=s.game_key AND p.sport=s.sport JOIN docs d ON d.doc_id=p.doc_id
 WHERE s.sport='nba' AND ((s.game_date_pt BETWEEN '2026-10-21' AND '2026-11-15') OR (s.game_date_pt BETWEEN '2026-11-16' AND '2026-11-23'))
), entries AS (
 SELECT d.split,d.doc_id,j.type,j.value FROM d JOIN json_each(d.meta_json,'$.json.injury_or_rotation_notes') j
 WHERE json_valid(d.meta_json)
)
SELECT split,COUNT(*),SUM(type='object'),SUM(json_type(value,'$.player') IS NOT NULL),SUM(json_type(value,'$.note') IS NOT NULL),COUNT(DISTINCT doc_id) FROM entries GROUP BY split"""
sql={r[0]:{'entries':r[1],'objects':r[2],'player_key':r[3],'note_key':r[4],'nonempty_documents':r[5]} for r in c.execute(q)}
c.close()
a=json.loads((P/'content_summary.json').read_text());b=json.loads((P/'key_summary.json').read_text())
checks={}
for s,x in sql.items():
    checks[s]=(x['entries']==a[s]['counts']['list_total_entries']==b[s]['objects'] and x['objects']==x['entries'] and x['player_key']==b[s]['keys']['player']['entries'] and x['note_key']==b[s]['keys']['note']['entries'] and x['nonempty_documents']==b[s]['keys']['player']['documents'])
(P/'verification.json').write_text(json.dumps({'sql':sql,'matches':checks},indent=2,sort_keys=True)+'\n')
print(json.dumps({'sql':sql,'matches':checks},indent=2,sort_keys=True))
if not all(checks.values()):raise SystemExit(1)
