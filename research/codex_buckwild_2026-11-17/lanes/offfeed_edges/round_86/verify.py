"""Independently recompute matched counts and economic point estimates."""
import json,sqlite3,math
from pathlib import Path
p=Path(__file__).resolve().parent
receipts=json.loads((p.parent/'round_80/settlement_receipts.json').read_text())['settlements']
claimed=json.loads((p/'audit_results.json').read_text())['cells']
c=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
out=[]
for x in claimed:
 rows=c.execute('select p.*,g.kickoff_utc from paper p join games g using(game_id) where p.hyp=? and g.sport=? and p.created_utc between ? and ?', (x['hyp'],x['sport'],'2026-11-25T08:00:00Z','2026-11-29T11:55:00Z')).fetchall()
 a=[]
 for r in rows:
  m=receipts.get(r['ticker'],{})
  if r['created_utc']>=r['kickoff_utc'] or m.get('ticker')!=r['ticker'] or m.get('event_ticker')!=r['event_ticker'] or m.get('status') not in ('settled','finalized') or m.get('result') not in ('yes','no'):continue
  a.append((r['price'],int(r['side']==m['result'])))
 fee=lambda v:.07*v*(1-v)
 cost=sum(v+fee(v) for v,y in a)
 roi=sum(y-v-fee(v) for v,y in a)/cost if cost else None
 assert len(a)==x['matched'] and sum(y for v,y in a)==x['wins']
 assert roi is None or math.isclose(roi,x['roi'],abs_tol=1e-12)
 out.append({'sport':x['sport'],'hyp':x['hyp'],'n':len(a),'wins':sum(y for v,y in a),'roi':roi})
(p/'verification.json').write_text(json.dumps({'independent_point_estimate_recompute':out,'limitations':'Same source and receipts; no source authentication, interval verification or live fills.'},indent=2)+'\n')
print('Four point estimates and counts independently reproduced.')
