import json
from pathlib import Path
import pandas as pd
root=Path('data/raw/nfl_v2/sources')
for path in root.glob('*.csv*'):
 d=pd.read_csv(path,low_memory=False)
 if 'game_id' in d and 'total_line' in d:
  print(path)
  print(d[d.game_id.isin(['2026_07_NYG_HOU','2026_07_DEN_ARI'])][['game_id','total_line','spread_line']].to_string(index=False))
