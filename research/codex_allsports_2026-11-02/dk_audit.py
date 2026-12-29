"""Paired exact-line DraftKings quote audit; no inference from another book."""
import gzip,json,sqlite3,sys
from pathlib import Path
from collections import defaultdict
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import numpy as np
from models.sport_priors.data import ROOT
from models.sport_priors.validation import cluster_interval
from graded import american,timestamp
OUT=Path(__file__).resolve().parent
c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
unique={};out=[];exclusions=defaultdict(int)
with gzip.open(OUT/'replay_rows.jsonl.gz','rt') as f:
 for r in map(json.loads,f):
  key=(r['sport'],r['event'],r['player'],r['market'],r['line'],r['side'])
  if key not in unique or timestamp(r['issued'])<timestamp(unique[key]['issued']):unique[key]=r
for r in unique.values():
 q=c.execute("select id,price,fetched_at,pregame from quotes where event_id=? and book='DraftKings' and market=? and player=? and line=? and selection=? and fetched_at<=? order by fetched_at desc,id desc limit 1",
    (r['event'],'PROP:'+r['market'],r['player'],r['line'],r['side'],r['issued'])).fetchone()
 if not q:
  exclusions['no exact quote before issue']+=1;continue
 age=(timestamp(r['issued'])-timestamp(q['fetched_at'])).total_seconds()
 if not q['pregame'] or age>900 or age<0:
  exclusions['quote stale or not pregame']+=1;continue
 be=american(q['price'])
 if be is None:
  exclusions['invalid American price']+=1;continue
 out.append(dict(sport=r['sport'],market=r['market'],side=r['side'],gid=r['gid'],quote_id=q['id'],quote_at=q['fetched_at'],
                 issued_at=r['issued'],p=r['after'],y=r['y'],price=q['price'],be=be,pnl=r['y']/be-1,predicted_return=r['after']/be-1))
grouped=defaultdict(list)
for r in out:grouped[(r['sport'],r['market'],r['side'])].append(r)
summary=[]
for key,rs in sorted(grouped.items()):
 positive=[r for r in rs if r['predicted_return']>0]
 summary.append(dict(sport=key[0],market=key[1],side=key[2],n=len(rs),games=len({r['gid'] for r in rs}),
  hit=float(np.mean([r['y'] for r in rs])),pred=float(np.mean([r['p'] for r in rs])),break_even=float(np.mean([r['be'] for r in rs])),
  realized_return=float(np.mean([r['pnl'] for r in rs])),predicted_return=float(np.mean([r['predicted_return'] for r in rs])),
  game_cluster_95=cluster_interval([r['pnl'] for r in rs],[r['gid'] for r in rs]),
  positive_edge_n=len(positive),positive_edge_return=float(np.mean([r['pnl'] for r in positive])) if positive else None,
  positive_edge_95=cluster_interval([r['pnl'] for r in positive],[r['gid'] for r in positive]) if positive else None))
(OUT/'dk_results.json').write_text(json.dumps(dict(n=len(out),exclusions=dict(exclusions),summary=summary),indent=2))
print(len(out),'matched DK quotes',dict(exclusions))
