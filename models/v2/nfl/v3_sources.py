"""Free nflverse PBP/FTN ingestion with cached HTTP results and chunked CSV fallback."""
import sys,json
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'market'))
from fetch_sources import fetch
import pandas as pd
ROOT=Path(__file__).resolve().parents[3]
def main():
 logs=[];pieces=[]
 for season in range(2020,2027):
  url=f'https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{season}.csv.gz'
  m,p=fetch(url,'nfl','.csv.gz');logs.append(m)
  if m['status']!=200:continue
  needed=['game_id','posteam','defteam','epa','pass','rush','qb_dropback','air_yards','receiver_player_id','complete_pass','yards_gained']
  sums=[]
  for chunk in pd.read_csv(p,compression='gzip',usecols=lambda c:c in needed,chunksize=100000,low_memory=False):
   chunk=chunk[chunk.posteam.notna()&chunk.defteam.notna()];chunk['plays']=1
   chunk['pass_epa']=chunk.epa*chunk['pass'];chunk['pass_plays']=chunk['pass']
   sums.append(chunk.groupby(['game_id','posteam','defteam'])[['epa','plays','pass_epa','pass_plays','qb_dropback']].sum())
  if sums:pieces.append(pd.concat(sums).groupby(level=[0,1,2]).sum().reset_index())
  print('PBP',season,m['status'],m['bytes'],flush=True)
 # FTN is play-level charting, not a complete route denominator; cache availability explicitly.
 for season in range(2022,2027):
  m,p=fetch(f'https://github.com/nflverse/nflverse-data/releases/download/ftn_charting/ftn_charting_{season}.csv','nfl','.csv');logs.append(m);print('FTN',season,m['status'],m['bytes'],flush=True)
 out=ROOT/'data/raw/nfl_v2/v3';out.mkdir(exist_ok=True)
 if pieces:pd.concat(pieces,ignore_index=True).to_csv(out/'pbp_teams.csv',index=False)
 (out/'sources.json').write_text(json.dumps(logs,indent=2))
if __name__=='__main__':main()
