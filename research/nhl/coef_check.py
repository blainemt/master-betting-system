"""Check Strategy Lab exp209 frozen coefficients vs my spec fits. Full-window fits on Dabble NHL rows through Dec 7 (same harness as b2b_goalie_test.py)."""
import sys,json,numpy as np,pandas as pd
from pathlib import Path
M='/workspace/master-betting/research/matchup_features';sys.path.insert(0,M)
from p2_core import prep,fit,design
C=Path(__file__).parent/'goalie_features_cache'
f=pd.read_pickle(C/'team_goalie_flags.pkl');f['gd']=f.date.dt.strftime('%Y-%m-%d')
y=prep(pd.read_pickle(f'{M}/scratch_calib_nhl_dabble.pkl'));y=y[y.pt_date<='2026-12-07'].copy()
y['gd']=pd.to_datetime(y.start_utc,utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
g=pd.read_pickle(f'{M}/scratch_nhl_games.pkl')
tm=g[['name','date','team']].drop_duplicates(['name','date']).rename(columns={'name':'player','date':'gd'})
y=y.merge(tm,on=['player','gd'],how='left').merge(f.drop(columns=['date']),on=['team','gd'],how='left')
y['over']=(y.sgn>0).astype(float);y['under']=1-y.over
y['backup']=y.backup.fillna(0).astype(float);y['backup_x_over']=y.backup*y.over;y['backup_x_under']=y.backup*y.under
y['opp_backup']=y.opp_backup.fillna(0).astype(float);y['opp_backup_x_over']=y.opp_backup*y.over;y['opp_backup_x_under']=y.opp_backup*y.under
y['team_b2b']=y.team_b2b.fillna(0).astype(float)
y['oppq_s']=y.opp_g_q.fillna(0)*100*y.sgn;y['ownq_s']=y.g_q.fillna(0)*100*y.sgn
out={'n_rows':int(len(y)),'pt_date_max':str(y.pt_date.max()),'team_b2b_rate':round(float(y.team_b2b.mean()),4)}
for nm,cols in {'B1_full':[],'own_backup_only':['backup_x_over','backup_x_under'],
  'all_goalie_goalie_flags_only':['oppq_s','ownq_s','opp_backup_x_over','opp_backup_x_under','backup_x_over','backup_x_under']}.items():
    w=fit(design(y,cols),y.y.values.astype(float));out[nm]=dict(zip(['icpt','logit']+cols,np.round(w,6).tolist()))
y2=y[y.team.notna()]
out['n_rows_with_team']=int(len(y2))
for nm,cols in {'B1_full_on_team_joined':[],'own_backup_only_on_team_joined':['backup_x_over','backup_x_under']}.items():
    w=fit(design(y2,cols),y2.y.values.astype(float));out[nm]=dict(zip(['icpt','logit']+cols,np.round(w,6).tolist()))
json.dump(out,open(Path(__file__).parent/'coef_check_2026-12-08.json','w'),indent=1);print(json.dumps(out,indent=1))
