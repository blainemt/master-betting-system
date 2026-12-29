import pandas as pd,pyarrow.parquet as pq,json,collections
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
B=pq.read_table(F/'jobs/afl14_inputs/books.parquet',columns=['sport','market','phase','bookmaker','source','game_date']).to_pandas()
print(pd.crosstab(B.sport,B.phase).to_string())
print(B.bookmaker.value_counts().to_dict())
print(B.source.value_counts().to_dict())
del B
T=pd.read_parquet(F/'jobs/afl7_inputs/tickets.parquet')
print(T.head(3).to_string())
print(T[['stake','pnl']].describe().to_string())
print('dec26',T[T.date_max=='2026-12-26'][['stake','pnl']].agg(['count','sum']).to_string())
print(T.sports.value_counts().head(20).to_dict())
G=pd.read_parquet(F/'jobs/afl7_inputs/game_context.parquet')
print(G.head(3).to_string())
E=pd.read_parquet(F/'jobs/afl14_inputs/events.parquet')
print(E.tail(3).to_string())
print(E.groupby('sport').game_date.agg(['min','max']).to_string())
