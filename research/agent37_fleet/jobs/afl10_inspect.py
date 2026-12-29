import sys,pandas as pd,numpy as np,json,hashlib
from pathlib import Path
sys.path.insert(0,'/workspace/master-betting/research/agent37_fleet/jobs')
import afl10_join as j
E=pd.read_parquet(j.TMP/'event_consensus.parquet')
G=pd.read_parquet(j.TMP/'game_board.parquet',columns=['sport','game_key','game_date','ticker','family'])
G=G[(G.sport=='NCAAB')&(G.game_date>='2026-12-14')]
M=j.mapper(E,G)
print('NCAAB recent mapped',G[G.game_key.isin(M)].game_key.nunique(),G.game_key.nunique())
print(G[~G.game_key.isin(M)].drop_duplicates('game_key').head(10).to_string())
D=pd.read_parquet(j.OUT/'crossbook.parquet')
print(D[D.horizon=='primary'].groupby(['sport','settlement_source']).leg_key.nunique().to_string())
