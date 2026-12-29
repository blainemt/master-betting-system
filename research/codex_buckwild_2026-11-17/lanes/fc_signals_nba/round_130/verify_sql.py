#!/usr/bin/env python3
"""Independent aggregate SQL JSON1 check, limited to allowed schedule dates."""
import json,sqlite3
from pathlib import Path
from urllib.parse import quote
p=Path(__file__).resolve().parent
c=sqlite3.connect('file:'+quote(str(p.parents[3]/'firecrawl_sources/fc_signals.db'))+'?mode=ro',uri=True,timeout=30);c.execute('pragma query_only=on');c.execute('begin')
window="s.sport='nba' AND ((s.game_date_pt BETWEEN '2026-10-21' AND '2026-11-15') OR (s.game_date_pt BETWEEN '2026-11-16' AND '2026-11-23'))"
base="CASE WHEN s.game_date_pt <= '2026-11-15' THEN 'discovery' ELSE 'validation' END"
pick=c.execute(f"""SELECT {base} split, count(*), SUM(CASE WHEN json_valid(p.raw) AND json_type(p.raw,'$.injury_or_rotation_notes') IS NULL THEN 1 ELSE 0 END) FROM schedule s JOIN picks p ON s.game_key=p.game_key AND s.sport=p.sport WHERE {window} GROUP BY split""").fetchall()
query=f"""WITH pairs AS (SELECT DISTINCT {base} AS split,s.game_key,p.doc_id FROM schedule s JOIN picks p ON p.game_key=s.game_key AND p.sport=s.sport WHERE {window}), flags AS (SELECT pairs.split,pairs.game_key,pairs.doc_id, CASE WHEN json_valid(d.meta_json) THEN CASE WHEN json_type(d.meta_json,'$.json.injury_or_rotation_notes')='array' THEN json_array_length(d.meta_json,'$.json.injury_or_rotation_notes')>0 WHEN json_type(d.meta_json,'$.json.injury_or_rotation_notes')='object' THEN EXISTS(SELECT 1 FROM json_each(d.meta_json,'$.json.injury_or_rotation_notes')) WHEN json_type(d.meta_json,'$.json.injury_or_rotation_notes')='text' THEN length(trim(json_extract(d.meta_json,'$.json.injury_or_rotation_notes')))>0 WHEN json_type(d.meta_json,'$.json.injury_or_rotation_notes') IN ('true','false','integer','real') THEN 1 ELSE 0 END ELSE 0 END AS present FROM pairs JOIN docs d ON d.doc_id=pairs.doc_id) SELECT split,COUNT(*),COUNT(DISTINCT doc_id),SUM(present),COUNT(DISTINCT CASE WHEN present THEN doc_id END),COUNT(DISTINCT CASE WHEN present THEN game_key END) FROM flags GROUP BY split"""
doc=c.execute(query).fetchall(); out={'pick_sql':pick,'document_sql':doc,'document_columns':['split','game_document_associations','distinct_documents','nonempty_associations','distinct_nonempty_documents','distinct_nonempty_games']}
(p/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2)); c.close()
