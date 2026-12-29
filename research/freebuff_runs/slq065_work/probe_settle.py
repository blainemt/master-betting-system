import duckdb, json, glob, pandas as pd, numpy as np, sys
sys.path.insert(0,'research/freebuff_runs')
import importlib.util
spec=importlib.util.spec_from_file_location('fbq568','research/freebuff_runs/fbq568_ml_discrete_count_hurdle_kelly_low_count_props.py')
fbq=importlib.util.module_from_spec(spec); spec.loader.exec_module(fbq)
res_map,res_rows,res_settled,res_dates=fbq.load_results_map()
print('results map',len(res_map),'settled',res_settled,'dates',res_dates)
nba=fbq._parse_nba_box(); nhl=fbq._parse_nhl_box()
print('nba box',nba.shape,'nhl box',nhl.shape)
print('nba example',nba[['gid','sd','name_norm','threes','assists','points','dnp']].head(3).to_string())
print('nhl example',nhl.head(3).to_string())
