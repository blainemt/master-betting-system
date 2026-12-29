#!/usr/bin/env python3
"""Independent SQL check of the source pairing and conservative time gate."""
import json,sqlite3
from pathlib import Path
D=Path(__file__).resolve().parent
c=sqlite3.connect('file:research/firecrawl_sources/fc_signals.db?mode=ro',uri=True)
c.execute('PRAGMA query_only=ON')
q='''WITH p AS (
 SELECT s.game_date_pt AS d,s.game_key AS g,c.source AS source,c.scrape_time AS receipt,
 count(*) AS n, sum(c.side='home') AS h,sum(c.side='away') AS a,
 sum(c.pct_bets>=70 AND c.pct_bets<=100) AS heavy,
 sum(c.pct_bets IS NULL OR c.pct_bets<0 OR c.pct_bets>100) AS bad,
 min(c.scraped_before_tip) AS pre_min,max(c.scraped_before_tip) AS pre_max,
 min(s.tip_time) AS tip,max(s.tip_time) AS tipmax,
 min(c.tip_time) AS ctip,max(c.tip_time) AS ctipmax
 FROM schedule s JOIN consensus c ON s.sport=c.sport AND s.game_key=c.game_key
 WHERE s.sport='cbb' AND s.game_date_pt BETWEEN '2026-10-21' AND '2026-11-23' AND c.market='moneyline'
 GROUP BY s.game_date_pt,s.game_key,c.source,c.scrape_time
), v AS (
 SELECT *, CASE WHEN d<='2026-11-15' THEN 'discovery' ELSE 'validation' END AS split
 FROM p WHERE n=2 AND h=1 AND a=1 AND bad=0 AND heavy=1
 AND tip=tipmax AND tip=ctip AND tip=ctipmax AND julianday(tip) IS NOT NULL AND julianday(receipt) IS NOT NULL
)
SELECT split,count(*),sum(pre_min=1 AND pre_max=1),sum(julianday(receipt)<=julianday(tip)),sum(julianday(receipt)>julianday(tip)) FROM v GROUP BY split'''
r={row[0]:{'valid_pair_heavy_timed_groups':row[1],'both_pregame_flagged':row[2],'receipt_no_later_than_scheduled_tip':row[3],'receipt_after_scheduled_tip':row[4]} for row in c.execute(q)}
s=json.loads((D/'results.json').read_text())
for split,x in r.items():
 assert x['valid_pair_heavy_timed_groups']==s['splits'][split]['groups']['valid_times']
 assert x['both_pregame_flagged']==s['splits'][split]['groups'].get('both_pregame_flagged',0)
out={'sql_independent_counts':r,'verified':'pairing and timing gate only; not source identity, provider vintage, Kalshi quote or settlement'}
(D/'verification.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out,indent=2,sort_keys=True))
