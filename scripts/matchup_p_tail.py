"""Post-test descriptive fixed incumbent85+ tail audit, never a selector."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import pandas as pd
from models.v2.nfl.v4_metrics import evaluate
out={}
for market in ('player_reception_yds','player_receptions','player_rush_yds'):
 d=pd.read_pickle(ROOT/f'data/raw/matchup_P/rows_{market}.pkl.gz');d=d[d.season>=2025];out[market]={}
 for side in ('More','Less'):
  p=d.incumbent if side=='More' else 1-d.incumbent;z=d[p>=.85].copy();a=z.candidate_combined if side=='More' else 1-z.candidate_combined;y=z.truth if side=='More' else 1-z.truth
  out[market][side]={'scores':evaluate(z,after='candidate_combined',affected=False,seed=10302030),'incumbent_mean':float(p[p>=.85].mean()) if len(z) else None,'candidate_mean':float(a.mean()) if len(z) else None,'hit':float(y.mean()) if len(z) else None,'candidate_still85':int((a>=.85).sum())}
(ROOT/'research/loop_runs/matchup_2026-10-30/P_TAILS.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print('P fixed incumbent85+ tails: descriptive only; no calibration or selector promotion')
