import json,collections,re
from pathlib import Path
import pandas as pd,pyarrow.parquet as pq
F=Path('/workspace/master-betting/research/agent37_fleet')
pd.set_option('display.width',220);pd.set_option('display.max_columns',100)
def rd(p,cols=None):
 return pq.ParquetFile(F/p).read(columns=cols).to_pandas()
T=rd('jobs/afl8_inputs/ticket_legs.parquet')
print('TICKETS',len(T),T.combo.nunique())
for c in ['outcome','ticket_result','timing','side','sport']:
 print(c,T[c].value_counts(dropna=False).head(15).to_dict())
print(T.head(3).to_string())
print('dec26',T[T.game_date=='2026-12-26'].head(5).to_string())
print('dec26 counts',len(T[T.game_date=='2026-12-26']),T[T.game_date=='2026-12-26'].combo.nunique())
K=rd('jobs/afl14_inputs/kalshi.parquet')
print('KALSHI')
print(K.head(4).to_string())
print(K.groupby(['sport','market','side'],dropna=False).size().to_string())
print('high',int((K.ask>=.8).sum()))
B=rd('jobs/afl10_inputs/crossbook.parquet')
print('CROSSBOOK',B.head(3).to_string())
for c in ['timing','source','horizon','benchmark','sb_kind','family']:
 print(c,B[c].value_counts(dropna=False).head(20).to_dict())
