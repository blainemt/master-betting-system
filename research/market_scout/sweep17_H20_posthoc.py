#!/usr/bin/env python3
"""POST-HOC (labeled) CIs for sweep 17 total-side cells, chosen after viewing descriptive cells."""
import sys, json
sys.argv=['x','2026-12-03','2026-12-08']
src=open('/workspace/master-betting/research/market_scout/sweep17_H20_score.py').read().split("B=[(0.01")[0]
exec(src)
cells={'total_yes_ask_ge_075':[r for r in rows if r['mk']=='total' and r['side']=='yes' and r['ask']>=0.75],
'total_no_075_090':[r for r in rows if r['mk']=='total' and r['side']=='no' and 0.75<=r['ask']<0.90],
'spread_all_ask_ge_090':[r for r in rows if r['mk']=='spread' and r['ask']>=0.90],
'total_all_ask_ge_090':[r for r in rows if r['mk']=='total' and r['ask']>=0.90]}
o={k:stat(v) for k,v in cells.items()}
json.dump(o,open('/workspace/master-betting/research/market_scout/sweep17_H20_posthoc.json','w'),indent=1)
for k,v in o.items(): print(k,v)
