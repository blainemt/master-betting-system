import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import json,sqlite3,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from models.sport_priors.data import load,ROOT
from models.sport_priors.games import fit_games
OUT=Path(__file__).resolve().parent
c=sqlite3.connect(f'file:{ROOT}/data/game_lines.db?mode=ro',uri=True)
source_counts=[dict(zip(['sport','source','market','n'],r)) for r in c.execute('select sport,source,market,count(*) from game_lines group by sport,source,market')]
results={}
for sport in ('nhl','nfl','cfb'):
 _,games=load(sport)
 result,artifact=fit_games(games,sport)
 results[sport]=result
 (OUT/f'{sport}_game_artifacts.json').write_text(json.dumps(artifact,indent=2))
 print(sport,{m:{s:v['after']['logloss'] for s,v in r.get('tests',{}).items()} for m,r in result.items()},flush=True)
(OUT/'game_results.json').write_text(json.dumps(dict(source_counts=source_counts,results=results,nhl_lines='fixed 0 margin / 6 total; no archive-line edge claimed'),indent=2))
