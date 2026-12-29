import pandas as pd,json
from pathlib import Path
I=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl15_inputs')
C=pd.read_parquet(I/'contracts.parquet')
c=C[C.sport=='NCAAF']
print(c[['sport','game_key','game_date','ticker','family']].drop_duplicates('game_key').head(12).to_string())
E=pd.read_parquet(I/'events.parquet')
print(E[(E.sport=='NCAAF')].head(8).to_string())
A=json.load(open(I/'team_aliases.json'))
print('alias keys',A['alias'].keys(),'abbr',A['abbr'].keys())
B=pd.read_parquet(I/'books.parquet',columns=['sport','game_date','market','t','bookmaker'])
b=B[(B.sport=='NCAAF')&(B.game_date>='2026-08-01')]
print(b.groupby(['market','bookmaker'],observed=True).t.agg(['size','count']).to_string())
