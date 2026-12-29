import json,collections,re
from pathlib import Path
import pandas as pd
F=Path('/workspace/master-betting/research/agent37_fleet')
T=pd.read_parquet(F/'jobs/afl7_inputs/tickets.parquet')
known=set(T.combo)
types=collections.Counter();samples={};legkeys=collections.Counter();grades=collections.Counter()
for line in open('/workspace/master-betting/data/real_kalshi_combos.jsonl'):
 x=json.loads(line)
 typ=str(x.get('row_type') or x.get('event') or 'other')
 types[typ]+=1
 cid=x.get('ticker') or x.get('market_ticker') or x.get('mve')
 if typ not in samples and cid in known:
  samples[typ]={k:str(v)[:350] for k,v in x.items() if k in ['event','row_type','ticker','market_ticker','mve','ref_id','settlement_ref_id','slate_date','placed_at','ts_pt','stake','pnl','cost','fees','fee','payout','ticket_result','result','won','legs','missed_legs','missed_legs_detail','leg_hits','hit_legs_final','missed_legs_final','is_correction','corrects_ref_id','supersedes_ref_id','paper','placed']}
 if typ=='leg_grades' and cid in known:
  grades[tuple(sorted(x.keys()))]+=1
print(types)
for k,v in samples.items():print('\n',k,json.dumps(v))
print('grade keys',grades.most_common(3))
