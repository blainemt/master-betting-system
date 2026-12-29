"""Rebuild pbp_teams for 2020-2024 (same logic as models/v2/nfl/v3_sources.py) into work/; 2025-26 taken from the current live file."""
import io,urllib.request,pandas as pd
from pathlib import Path
W=Path(__file__).resolve().parent/'work'
needed=['game_id','posteam','defteam','epa','pass','rush','qb_dropback']
pieces=[]
for s in range(2020,2025):
 body=urllib.request.urlopen(urllib.request.Request(f'https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{s}.csv.gz',headers={'User-Agent':'Mozilla/5.0'}),timeout=300).read()
 sums=[]
 for ch in pd.read_csv(io.BytesIO(body),compression='gzip',usecols=lambda c:c in needed,chunksize=100000,low_memory=False):
  ch=ch[ch.posteam.notna()&ch.defteam.notna()].copy();ch['plays']=1;ch['pass_epa']=ch.epa*ch['pass'];ch['pass_plays']=ch['pass']
  sums.append(ch.groupby(['game_id','posteam','defteam'])[['epa','plays','pass_epa','pass_plays','qb_dropback']].sum())
 pieces.append(pd.concat(sums).groupby(level=[0,1,2]).sum().reset_index());print(s,len(body),len(pieces[-1]),flush=True)
cur=pd.read_csv('/workspace/master-betting/data/raw/nfl_v2/v3/pbp_teams.csv')
pd.concat(pieces+[cur],ignore_index=True).to_csv(W/'pbp_teams_full.csv',index=False)
