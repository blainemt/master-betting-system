"""Read-only grouped collector inventory. Does not compute unverified closing moves."""
import sqlite3,json,datetime
from pathlib import Path
p=Path(__file__).resolve().parent
c=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True,timeout=20)
c.execute('pragma query_only=on')
h=['W1a','W1b','W1c','W1e','W1e2','W1a2','W1m','S1L','S1P','S1eL','S1eP','N1b']
q='select p.hyp,coalesce(g.sport,\'?\'),count(*),count(distinct p.game_id),sum(p.result is not null),count(distinct case when p.result is not null then p.game_id end) from paper p left join games g on p.game_id=g.game_id where p.hyp in ('+','.join('?'*len(h))+') group by p.hyp,g.sport order by p.hyp,g.sport'
rows=[dict(zip(['hyp','sport','entries','games','graded','graded_games'],r)) for r in c.execute(q,h)]
follow=c.execute("select count(*) from n1_follow f join paper p on p.id=f.paper_id where p.hyp='N1b' and f.mid_30 is not null and f.mid_30_utc is not null").fetchone()[0]
out={'at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'rows':rows,'N1b_30min_followups':follow,'note':'Database inventory, not settlement reconciliation; all rows captured forward.'}
(p/'status_fast.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
