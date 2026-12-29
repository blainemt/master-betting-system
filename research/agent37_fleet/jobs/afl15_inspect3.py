import json,collections,re
from pathlib import Path
import pandas as pd,pyarrow.parquet as pq
F=Path('/workspace/master-betting/research/agent37_fleet')
pd.set_option('display.width',220);pd.set_option('display.max_columns',100)
def rd(p,cols=None):return pq.ParquetFile(F/p).read(columns=cols).to_pandas()
C=rd('jobs/afl13_inputs/contracts.parquet')
print('families',C.family.value_counts(dropna=False).to_dict())
print(C.head(3).to_string())
print('dates',C.game_date.min(),C.game_date.max())
Q=pq.ParquetFile(F/'jobs/afl13_inputs/quote_events.parquet').read_row_group(0).slice(0,5).to_pandas()
print(Q.to_string())
A=rd('jobs/afl9_inputs/fullboard_features.parquet',['sport','game_key','game_date','ticker','side','family','ask','hit','timing','source','quote_ts','player_key','injury_status','team_pace'])
print('A9',A.family.value_counts(dropna=False).to_dict())
print(A.timing.value_counts(dropna=False).to_dict(),A.source.value_counts(dropna=False).to_dict())
print(A.head(3).to_string())
print('injury',A.injury_status.value_counts(dropna=False).to_dict())
S=rd('jobs/afl12_inputs/sportsbook_sequences.parquet')
print('SEQ',S.head(4).to_string())
print(S.benchmark.value_counts(dropna=False).to_dict())

rows=[];types=collections.Counter()
for line in open('/workspace/master-betting/data/real_kalshi_combos.jsonl'):
 if '2026-12-26' not in line and '26DEC26' not in line:continue
 x=json.loads(line)
 sl=x.get('slate_date')
 types[(str(x.get('row_type')),str(sl),str(x.get('is_correction')))]+=1
 if sl=='2026-12-26' and len(rows)<3:
  rows.append({k:(str(v)[:900]) for k,v in x.items() if k not in ['approval','gate']})
print(types)
for r in rows:print(json.dumps(r,indent=1))
