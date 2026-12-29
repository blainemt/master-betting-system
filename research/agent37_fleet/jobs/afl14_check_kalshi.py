
import pandas as pd,json
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
B=F/'jobs/afl14_stage/build'
for n in ['contracts.parquet','crossbook.parquet']:
 d=pd.read_parquet(B/n,columns=['sport','family','game_key','ticker','side'])
 print(n)
 print(pd.crosstab(d.sport.astype(str),d.family.astype(str)).to_string())
 print(d[d.sport.astype(str).isin(['NFL','NCAAF']) & d.family.astype(str).isin(['ML','Spread','Total'])].head(8).to_string())
p=B/'pairs_003.parquet'
import pyarrow.parquet as pq
print(pq.ParquetFile(p).schema_arrow)
