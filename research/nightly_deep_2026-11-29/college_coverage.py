#!/usr/bin/env python3
import os,json,hashlib
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
import pandas as pd
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;d=R/'research/college_pregame_2026-11-28';paths=[d/'kalshi_pregame_prices.parquet',d/'cfb_2026_replay_forecasts.parquet',d/'cbb_2026_27_replay_forecasts.parquet',d/'shadow/2026-11-28-v2.json'];p=pd.read_parquet(paths[0]);p=p[p.horizon=='last'];days=pd.to_datetime(p.scheduled_start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');p=p[days=='2026-11-28'];shadow=json.load(open(paths[3]));out={}
for s,series,file in [('cfb','KXNCAAF',paths[1]),('cbb','KXNCAAMB',paths[2])]:
 x=p[p.series.str.startswith(series)];ids=set(x.game_id.astype(str));f=pd.read_parquet(file);retro=set(f.game_id.astype(str));sh={str(v['game_id']) for v in shadow['forecasts'] if v['sport']==s};out[s]={'quoted_games':len(ids),'quoted_rows':len(x),'matched_replay_games':len(ids&retro),'matched_shadow_games':len(ids&sh)}
out={'coverage':out,'inputs_sha256':{str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'limitation':'Exact game_id intersection of the saved extract only; not a census of all prices or models.'};(O/'college_coverage.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
