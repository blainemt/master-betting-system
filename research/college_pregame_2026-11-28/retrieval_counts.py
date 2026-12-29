#!/usr/bin/env python3
from pathlib import Path
import json,pandas as pd
H=Path(__file__).resolve().parent;m=pd.read_parquet(H/'eligible_markets.parquet');seen=set()
for path in H.glob('candle_results_*.jsonl'):
 with path.open() as f:
  for line in f:
   try:r=json.loads(line)
   except json.JSONDecodeError:continue
   if not r.get('error'):seen.add(r['ticker'])
rows=[]
for (s,t),g in m.groupby(['series','tier']):
 done=sum(x in seen for x in g.ticker);rows.append({'series':s,'tier':t,'eligible_markets':len(g),'retrieved':done,'not_retrieved':len(g)-done,'eligible_games':int(g.game_id.nunique())})
(H/'retrieval_counts.json').write_text(json.dumps(rows,indent=2)+'\n');print(json.dumps(rows,indent=2))
