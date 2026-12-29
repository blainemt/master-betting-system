"""Bounded aggregate only; never export scraped text or player records."""
import sqlite3,json,hashlib,collections
from pathlib import Path
from practice_parser import parse
P=Path(__file__).resolve().parent
c=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True)
rows=c.execute("select slot,received_utc,markdown,hidden from fc_pages where source=? and received_utc>=? order by received_utc",('nfl_practice','2026-11-25T00:00:00Z')).fetchall()
out=[]
for slot,received,md,hidden in rows:
 p=parse(md,received,hidden)
 out.append({'slot':slot,'received_utc':received,'sha256':hashlib.sha256((md or '').encode()).hexdigest(),'bytes':len((md or '').encode()),'hidden_flag':hidden,'accepted_rows':len(p['rows']),'conflicts':p['conflicts'],'reason':p['reason']})
summary={'pages':len(rows),'accepted_player_days':sum(r['accepted_rows'] for r in out),'hidden_flagged':sum(r['hidden_flag']==1 for r in out),'receipts':out,'caveat':'No team, player, exact date or first-news confirmation inferred from flattened lists.'}
(P/'practice_coverage.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
