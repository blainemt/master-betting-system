import importlib.util
from pathlib import Path
import pandas as pd
import pytest


def test_weekly_market_weight_uses_only_earlier_dates():
 path=Path(__file__).resolve().parents[1]/'research/loop_runs/gap_register_2026-10-30/i_nfl_anchor.py'
 spec=importlib.util.spec_from_file_location('i_nfl_anchor_test',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 rows=[dict(date='2024-10-01',season=2024,week=5,game_id=str(i//10),market_p=.5,incumbent=.8,truth=1) for i in range(200)]
 rows += [dict(date='2024-10-08',season=2024,week=6,game_id='future',market_p=.5,incumbent=.8,truth=0)]
 frame=pd.DataFrame(rows);a,fits=module.walk_forward(frame)
 assert a.loc[:199,'anchored'].isna().all()
 assert fits[0]['train_max_date']=='2024-10-01'
 assert a.loc[200,'weight']==1
 frame.loc[200,'truth']=1;b,_=module.walk_forward(frame)
 assert b.loc[200,'anchored']==pytest.approx(a.loc[200,'anchored'])
