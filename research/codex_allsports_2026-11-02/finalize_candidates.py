"""Generate reviewable slate files and a compact inventory; never place orders."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import gzip,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from models.sport_priors.candidates import generate,RUN
summary=[]
for sport,days in [('nhl',['2026-11-03']),('nfl',['2026-11-05']),('cfb',[f'2026-11-{d:02d}' for d in range(3,8)])]:
 for day in days:
  result=generate(sport,day)
  text=json.dumps(result,indent=2,allow_nan=False)
  path=RUN/f'candidates_{sport}_{day}.json';path.write_text(text)
  with gzip.open(str(path)+'.gz','wt') as f:f.write(text)
  row=dict(sport=sport,date=day,games=len(result['scheduled_games']),probabilities=result['n_candidates'],flagged=result['n_flagged'],
      recorded_offers=sum(not r.get('hypothetical_contract') for r in result['candidates']),
      calibrated_cells=sum(r['calibration_proven'] for r in result['candidates']),
      game_probabilities=len(result['game_candidates']),unmatched_offers=len(result['unmatched']),file=path.name)
  summary.append(row);print(row,flush=True)
(RUN/'candidate_summary.json').write_text(json.dumps(summary,indent=2))
