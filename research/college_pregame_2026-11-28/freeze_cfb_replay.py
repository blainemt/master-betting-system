#!/usr/bin/env python3
"""Write the fixed retrospective CFB v2 2026 forecasts without prices/outcomes."""
import json,sys
from pathlib import Path
import pandas as pd
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'research/cbb'));sys.path.insert(0,str(ROOT))
from build_cfb_v2 import data
from shadow_cfb_v2 import cfb_v2_shadow

def main():
 out=HERE/'cfb_2026_replay_forecasts.parquet'
 if out.exists():raise SystemExit('replay forecast freeze already exists')
 games=[g for g in data([2026]) if g['date']<'2026-11-28'];schedule=pd.read_parquet(HERE/'cfb_schedule_2026.parquet');meta={str(r.game_id):r for r in schedule.itertuples()};groups={}
 for g in games:
  w=(pd.Timestamp(g['date'])-pd.Timedelta(days=pd.Timestamp(g['date']).dayofweek)).strftime('%Y-%m-%d');m=meta[g['event']]
  teams=[{'id':t['id'],'abbr':t['abbr'],'home':t['home'],'score':None,'stats':{}} for t in g['teams']]
  groups.setdefault(w,[]).append({'event':g['event'],'date':g['date'],'season':2026,'completed':False,'neutral':g['neutral'],'teams':teams,'start_utc':pd.Timestamp(m.game_date).isoformat(),'label':str(m.away_team)+' at '+str(m.home_team)})
 rows=[]
 for week,slate in sorted(groups.items()):
  result,_=cfb_v2_shadow(week,slate);rows.extend(result)
 frame=pd.DataFrame(rows);assert (frame.features_asof.isna() | (frame.features_asof < frame.start_utc.str[:10])).all();frame.to_parquet(out,index=False)
 print(json.dumps({'forecasts':len(frame),'weeks':len(groups),'first':frame.start_utc.min(),'last':frame.start_utc.max(),'no_outcomes_or_prices':True,'note':'retrospective; no R383 custody'},indent=2))
if __name__=='__main__':main()
