import sys,json,numpy as np,inspect
sys.dont_write_bytecode=True;sys.path.insert(0,'/workspace/master-betting')
from models.sport_priors import team_scores as ts
print(inspect.signature(ts.score_samples),inspect.signature(ts.masses))
art=json.load(open('/workspace/master-betting/research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json'))
F=json.load(open('game_forecasts.json'));k=next(iter(F))
s=ts.score_samples([F[k]['home_mean'],F[k]['away_mean']],art['nba']);print(type(s),getattr(s,'shape',None),s[:3] if hasattr(s,'__getitem__') else '')
print(inspect.getsource(ts.masses)[:1500])
