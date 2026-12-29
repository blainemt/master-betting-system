"""Summarize forward-paper bookkeeping, without changing or grading the DB."""
import sqlite3,json,datetime
from pathlib import Path
P=Path(__file__).resolve().parent
c=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True)
q="""select p.hyp,coalesce(g.sport,'unknown'),count(*),count(p.result),count(distinct p.game_id) from paper p left join games g on p.game_id=g.game_id where p.hyp in ('W1a','W1e','W1a2','W1m','S1L','S1P','N1b') group by 1,2 order by 1,2"""
out={'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'rows':[dict(zip(['hyp','sport','recorded','internally_graded','games'],r)) for r in c.execute(q)],'n1_followups_with_30min_mid':c.execute('select count(*) from n1_follow where mid_30 is not null and mid_30_utc is not null').fetchone()[0]}
(P/'forward_counts.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
