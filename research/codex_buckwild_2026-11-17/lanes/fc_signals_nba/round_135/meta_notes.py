#!/usr/bin/env python3
"""Count only stored F6 note types for two fixed pre-seal documents."""
import collections, json, sqlite3
from pathlib import Path
from archive_notes import spans
HERE=Path(__file__).resolve().parent
SAMPLES=(('discovery','2026-10-21','2026-11-15','0bc2358c','2026-11-12'),
         ('validation','2026-11-16','2026-11-23','0b1372db','2026-11-21'))

def leaves(value):
    if isinstance(value,str):
        if value.strip(): yield value.strip()
    elif isinstance(value,list):
        for v in value: yield from leaves(v)
    elif isinstance(value,dict):
        for v in value.values(): yield from leaves(v)

def inspect(raw):
    if not raw: return {'status':'metadata_missing'}
    try: meta=json.loads(raw)
    except (ValueError,TypeError): return {'status':'metadata_malformed'}
    if not isinstance(meta,dict) or 'json' not in meta: return {'status':'extraction_missing'}
    x=meta['json']
    if isinstance(x,str):
        try: x=json.loads(x)
        except ValueError: return {'status':'extraction_malformed'}
    if not isinstance(x,dict): return {'status':'object_missing'}
    if 'injury_or_rotation_notes' not in x: return {'status':'field_absent'}
    value=x['injury_or_rotation_notes']
    if value is None: return {'status':'null'}
    if not isinstance(value,(str,list,dict)): return {'status':'unexpected_scalar','field_type':type(value).__name__}
    nonempty=bool(value.strip()) if isinstance(value,str) else bool(value)
    strings=set(leaves(value))
    return {'status':'nonempty' if nonempty else 'empty','field_type':type(value).__name__,
            'unique_nonempty_strings':len(strings), 'strings_with_qualifying_span':sum(bool(spans(s)) for s in strings)}

def main():
    c=sqlite3.connect('file:research/firecrawl_sources/fc_signals.db?mode=ro',uri=True,timeout=10)
    c.row_factory=sqlite3.Row; c.execute('BEGIN'); outputs=[]
    for split,start,end,prefix,expected in SAMPLES:
        rows=c.execute('''SELECT DISTINCT p.doc_id,s.game_date_pt,p.game_key,d.meta_json
          FROM picks p JOIN schedule s ON s.game_key=p.game_key AND s.sport='nba'
          JOIN docs d ON d.doc_id=p.doc_id WHERE p.sport='nba' AND s.game_date_pt BETWEEN ? AND ?
          AND p.doc_id LIKE ? ORDER BY p.doc_id,s.game_date_pt,p.game_key''',(start,end,prefix+'%')).fetchall()
        out={'split':split,'id_prefix':prefix,'linked_rows':len(rows)};outputs.append(out)
        if not rows or len({r['doc_id'] for r in rows})!=1 or rows[0]['game_date_pt']!=expected:
            out['status']='ambiguous_or_unmatched';continue
        out['game_date_pt']=expected
        out.update(inspect(rows[0]['meta_json']))
    c.close()
    data={'scope':'two fixed pre-seal documents; stored metadata only; no notes or URLs persisted', 'documents':outputs}
    (HERE/'metadata_results.json').write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
    print(json.dumps(data,indent=2,sort_keys=True))
if __name__=='__main__':main()
